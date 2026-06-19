import pygame
import sys
import os
import math
import threading
import time
import cv2
import logging

logger = logging.getLogger(__name__)

try:
    import win32gui
    import win32con
    HAS_WIN32 = True
except ImportError:
    HAS_WIN32 = False

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core.storage import load_config, append_conversation
from core.brain import AIBrain, speak_response_text
from core.voice_recorder import VoiceRecorder
from core.expression_engine import CartoonFace
from core.face_detector import FaceRecognizer

pygame.init()

COLOR_BG = (13, 13, 17)
COLOR_TEXT = (220, 240, 255)
COLOR_DIM = (80, 90, 110)
COLOR_ACCENT = (0, 200, 255)
COLOR_PINK = (255, 0, 128)
COLOR_INPUT_BG = (22, 22, 30)
COLOR_BORDER = (50, 50, 65)
COLOR_GREEN = (0, 220, 120)

EMOTION_GLOW = {
    "happy": (100, 180, 255),
    "sad": (80, 120, 200),
    "thinking": (150, 180, 220),
    "neutral": (60, 70, 90),
}


class FrontendApp:
    def __init__(self):
        self.config = load_config()
        w = self.config.get("frontend_width", 400)
        h = self.config.get("frontend_height", 600)

        self.screen = pygame.display.set_mode((w, h), pygame.NOFRAME)
        pygame.display.set_caption("AI Companion")

        self.width = w
        self.height = h
        self.x = self.config.get("frontend_x", 100)
        self.y = self.config.get("frontend_y", 100)
        os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.x},{self.y}"

        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("Microsoft JhengHei", 16)
        self.font_response = pygame.font.SysFont("Microsoft JhengHei", 15)
        self.font_small = pygame.font.SysFont("Microsoft JhengHei", 12)

        self.face = CartoonFace(size=200)
        self.face_dt = 0

        self.brain = AIBrain(
            provider=self.config.get("ai_provider", "mock"),
            api_key=self.config.get("ai_api_key", ""),
            model_name=self.config.get("ai_model", "gemini-2.5-flash"),
            base_url=self.config.get("ai_base_url", ""),
        )
        self.recorder = VoiceRecorder()
        self.response_queue = []

        self.emotion = "neutral"
        self.robot_response = "你好！我是你的 AI 陪伴。\n按 TAB 輸入文字，按空白鍵語音對話。"
        self.user_message = ""
        self.is_typing = False
        self.is_listening = False
        self.is_thinking = False

        self.mouse_x_smooth = 0.0
        self.mouse_y_smooth = 0.0

        self.dragging = False
        self.drag_offset = (0, 0)

        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self.cap = None

        self.face_recognizer = FaceRecognizer()
        self.current_user = None
        self.last_greeting_time = 0
        self.greeting_cooldown = self.config.get("face_greeting_cooldown", 60)

        self.registering = False
        self.register_name = ""
        self.register_samples = []
        self.register_target = 5
        self.register_timer = 0
        self.register_interval = 800

        self.face_rect = None
        self.face_encoding = None

        self._update_window_pos()

    def _get_hwnd(self):
        if not HAS_WIN32:
            return None
        try:
            hwnd = pygame.display.get_wm_info()["window"]
            return hwnd
        except Exception:
            return None

    def _update_window_pos(self):
        hwnd = self._get_hwnd()
        if hwnd:
            win32gui.SetWindowPos(hwnd, 0, self.x, self.y, 0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)
        else:
            os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.x},{self.y}"

    def _start_drag(self, pos):
        self.dragging = True
        hwnd = self._get_hwnd()
        if hwnd:
            rect = win32gui.GetWindowRect(hwnd)
            self.drag_offset = (pos[0] - rect[0], pos[1] - rect[1])
        else:
            self.drag_offset = (pos[0] - self.x, pos[1] - self.y)

    def _do_drag(self, pos):
        if self.dragging:
            self.x = pos[0] - self.drag_offset[0]
            self.y = pos[1] - self.drag_offset[1]
            hwnd = self._get_hwnd()
            if hwnd:
                win32gui.SetWindowPos(hwnd, 0, self.x, self.y, 0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOZORDER)
            else:
                os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.x},{self.y}"
                pygame.display.set_mode((self.width, self.height), pygame.NOFRAME)

    def _stop_drag(self):
        self.dragging = False
        self.config["frontend_x"] = self.x
        self.config["frontend_y"] = self.y
        from core.storage import save_config
        save_config(self.config)

    def _handle_event(self, event):
        if event.type == pygame.QUIT:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.registering:
                    self.registering = False
                    self.register_name = ""
                    self.register_samples = []
                    self.robot_response = "註冊已取消。"
                    return True
                return False

            if self.is_typing:
                if event.key == pygame.K_BACKSPACE:
                    self.user_message = self.user_message[:-1]
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    msg = self.user_message.strip()
                    if msg:
                        if self.registering:
                            self._finish_registration(msg)
                        else:
                            self._send_message(msg)
                    self.is_typing = False
                    self.user_message = ""
                    pygame.key.stop_text_input()
                elif event.key == pygame.K_v and pygame.key.get_mods() & pygame.KMOD_CTRL:
                    try:
                        clip = pygame.scrap.get_text()
                        if clip:
                            self.user_message += clip
                    except Exception:
                        pass
                return True

            if event.key == pygame.K_TAB:
                self.is_typing = True
                self.user_message = ""
                pygame.key.start_text_input()
                return True

            if event.key == pygame.K_SPACE:
                self._toggle_voice()
                return True

        if event.type == pygame.TEXTINPUT and self.is_typing:
            self.user_message += event.text
            return True

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                mx, my = event.pos
                input_rect = pygame.Rect(20, self.height - 70, self.width - 80, 45)
                if input_rect.collidepoint(mx, my):
                    self.is_typing = True
                    self.user_message = ""
                    pygame.key.start_text_input()
                    return True
                mic_rect = pygame.Rect(self.width - 55, self.height - 68, 40, 40)
                if mic_rect.collidepoint(mx, my):
                    self._toggle_voice()
                    return True
                self._start_drag(event.pos)
                return True

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._stop_drag()
            return True

        if event.type == pygame.MOUSEMOTION:
            self._do_drag(event.pos)
            return True

        return True

    def _toggle_voice(self):
        if self.is_thinking:
            self.robot_response = "請稍候，AI 正在回應..."
            return

        if not self.recorder.is_recording:
            try:
                self.is_listening = True
                self.recorder.start()
                self.robot_response = "錄音中... (再按一次停止)"
            except Exception as e:
                self.is_listening = False
                self.robot_response = f"麥克風失敗: {e}"
        else:
            self.is_listening = False
            self.is_thinking = True
            self.robot_response = "分析中..."
            try:
                audio_bytes = self.recorder.stop()
                if audio_bytes and len(audio_bytes) > 1000:
                    image_bytes = self._capture_frame_bytes()
                    thread = threading.Thread(
                        target=self._call_ai, args=(None, image_bytes, audio_bytes), daemon=True
                    )
                    thread.start()
                else:
                    self.is_thinking = False
                    self.robot_response = "未錄到聲音，請再試一次。"
            except Exception as e:
                self.is_thinking = False
                self.robot_response = f"錄音失敗: {e}"

    def _send_message(self, msg):
        if self.is_thinking:
            self.robot_response = "請稍候，AI 正在回應..."
            return

        self.is_thinking = True
        self.robot_response = "思考中..."
        append_conversation("user", msg)
        user_context = f"[User: {self.current_user}] " if self.current_user else ""
        image_bytes = self._capture_frame_bytes()
        thread = threading.Thread(
            target=self._call_ai, args=(user_context + msg, image_bytes, None), daemon=True
        )
        thread.start()

    def _call_ai(self, prompt, image_bytes, audio_bytes):
        try:
            result = self.brain.query(prompt, image_bytes, audio_bytes)
            self.response_queue.append(result)
        except Exception as e:
            logger.error(f"AI call failed: {e}")
            self.response_queue.append({"emotion": "neutral", "response": f"AI 連線失敗: {e}"})

    def _capture_frame_bytes(self):
        if self.cap is None:
            return None
        try:
            ret, frame = self.cap.read()
            if not ret:
                return None
            ret_enc, buffer = cv2.imencode('.jpg', frame)
            if not ret_enc:
                return None
            return buffer.tobytes()
        except Exception:
            return None

    def _process_responses(self):
        if self.response_queue:
            data = self.response_queue.pop(0)
            self.emotion = data.get("emotion", "neutral")
            self.robot_response = data.get("response", "")
            self.is_thinking = False
            append_conversation("ai", self.robot_response, self.emotion)
            gender = self.config.get("voice_gender", "Female")
            speak_response_text(self.robot_response, gender)

    def _reload_config(self):
        new_cfg = load_config()
        provider_changed = (
            new_cfg.get("ai_provider") != self.config.get("ai_provider")
            or new_cfg.get("ai_api_key") != self.config.get("ai_api_key")
            or new_cfg.get("ai_model") != self.config.get("ai_model")
            or new_cfg.get("ai_base_url") != self.config.get("ai_base_url")
        )
        if provider_changed:
            self.brain.set_provider(
                new_cfg.get("ai_provider", "mock"),
                api_key=new_cfg.get("ai_api_key", ""),
                model_name=new_cfg.get("ai_model", ""),
                base_url=new_cfg.get("ai_base_url", ""),
            )
            logger.info(f"AI provider changed: {self.brain.mode} ({new_cfg.get('ai_model', '?')})")
        self.greeting_cooldown = new_cfg.get("face_greeting_cooldown", 60)
        self.config = new_cfg

    def _process_face(self):
        if self.cap is None or not self.config.get("face_recognition_enabled", True):
            return

        ret, frame = self.cap.read()
        if not ret:
            return

        face_rect, encoding, _ = self.face_recognizer.detect_and_encode(frame)
        self.face_rect = face_rect
        self.face_encoding = encoding

        if face_rect is not None and encoding is not None:
            x, y, w, h = face_rect
            frame_cx = x + w // 2
            frame_cy = y + h // 2
            frame_w = frame.shape[1]
            frame_h = frame.shape[0]
            self.face.gaze_x = (frame_cx / frame_w - 0.5) * 2.0
            self.face.gaze_y = (frame_cy / frame_h - 0.5) * 2.0

            if self.registering:
                self._handle_registration_sample(encoding)
            else:
                name, conf = self.face_recognizer.recognize(encoding)
                if name != "unknown" and name != self.current_user:
                    now = time.time()
                    if now - self.last_greeting_time > self.greeting_cooldown:
                        self.current_user = name
                        self.last_greeting_time = now
                        self.emotion = "happy"
                        self.robot_response = f"嗨，{name}！很高興又見到你！"
                        append_conversation("ai", self.robot_response, "happy")
                        gender = self.config.get("voice_gender", "Female")
                        speak_response_text(self.robot_response, gender)
                elif name == "unknown" and self.current_user is None:
                    now = time.time()
                    if now - self.last_greeting_time > self.greeting_cooldown:
                        self.last_greeting_time = now
                        self._start_registration()

    def _start_registration(self):
        self.registering = True
        self.register_name = ""
        self.register_samples = []
        self.register_timer = 0
        self.robot_response = "你是誰？請告訴我你的名字，我會記住你！"
        self.is_typing = True
        self.user_message = ""
        pygame.key.start_text_input()

    def _finish_registration(self, name):
        if not name:
            self.registering = False
            self.robot_response = "名字不能為空，註冊已取消。"
            return
        self.register_name = name
        self.register_timer = 0
        self.robot_response = f"好的 {name}，我正在記住你的臉... 請看著鏡頭"

    def _handle_registration_sample(self, encoding):
        if not self.registering or not self.register_name:
            return

        now = time.time() * 1000
        if now - self.register_timer < self.register_interval:
            return

        self.register_timer = now
        self.register_samples.append(encoding)
        remaining = self.register_target - len(self.register_samples)

        if remaining > 0:
            self.robot_response = f"正在採集... 還需要 {remaining} 個樣本"
        else:
            import numpy as np
            avg_encoding = np.mean(self.register_samples, axis=0).tolist()
            self.face_recognizer.register_user(self.register_name, avg_encoding)
            self.current_user = self.register_name
            self.registering = False
            self.register_name = ""
            self.register_samples = []
            self.emotion = "happy"
            self.robot_response = f"認識你了，{self.current_user}！以後我會記得你。"
            append_conversation("ai", self.robot_response, "happy")
            gender = self.config.get("voice_gender", "Female")
            speak_response_text(self.robot_response, gender)

    def _draw(self):
        self.screen.fill(COLOR_BG)

        if self.face_rect is None:
            mx, my = pygame.mouse.get_pos()
            face_cx = self.width // 2
            face_cy = 150
            raw_gx = (mx - face_cx) / max(1, face_cx)
            raw_gy = (my - face_cy) / max(1, face_cy)
            self.face.gaze_x += 0.15 * (raw_gx - self.face.gaze_x)
            self.face.gaze_y += 0.15 * (raw_gy - self.face.gaze_y)

        self.face.update(self.face_dt, self.face.gaze_x, self.face.gaze_y, self.emotion, self.is_thinking, self.is_listening)
        face_surf = self.face.draw()
        fx = self.width // 2 - face_surf.get_width() // 2
        fy = 50

        glow_color = EMOTION_GLOW.get(self.emotion, COLOR_DIM)
        glow_surf = pygame.Surface((230, 230), pygame.SRCALPHA)
        glow_alpha = int(15 + 10 * math.sin(time.time() * 2))
        pygame.draw.circle(glow_surf, (*glow_color, glow_alpha), (115, 115), 115)
        self.screen.blit(glow_surf, (fx - 15, fy - 15))
        self.screen.blit(face_surf, (fx, fy))

        info_y = fy + 210

        if self.brain.mode != "mock":
            status = "AI: ONLINE"
            status_color = COLOR_ACCENT
        else:
            status = "AI: MOCK (未連線)"
            status_color = COLOR_RED
        lbl_status = self.font.render(status, True, status_color)
        self.screen.blit(lbl_status, (self.width // 2 - lbl_status.get_width() // 2, info_y))

        cam_status = "CAM: ON" if self.cap else "CAM: OFF"
        cam_color = COLOR_ACCENT if self.cap else COLOR_DIM
        lbl_cam = self.font_small.render(cam_status, True, cam_color)
        self.screen.blit(lbl_cam, (20, info_y))

        if self.current_user:
            lbl_user = self.font_small.render(f"已辨識: {self.current_user}", True, COLOR_ACCENT)
            self.screen.blit(lbl_user, (self.width - lbl_user.get_width() - 20, info_y))
        elif self.registering:
            lbl_reg = self.font_small.render("註冊中...", True, COLOR_PINK)
            self.screen.blit(lbl_reg, (self.width - lbl_reg.get_width() - 20, info_y))
        elif self.face_rect is not None:
            lbl_face = self.font_small.render("偵測到人臉", True, COLOR_GREEN)
            self.screen.blit(lbl_face, (self.width - lbl_face.get_width() - 20, info_y))

        resp_y = info_y + 22
        resp_lines = self._wrap_text(self.robot_response, self.width - 40)
        for i, line in enumerate(resp_lines[:3]):
            lbl = self.font_response.render(line, True, COLOR_TEXT)
            self.screen.blit(lbl, (20, resp_y + i * 22))

        input_y = self.height - 70
        input_w = self.width - 80
        pygame.draw.rect(self.screen, COLOR_INPUT_BG, (20, input_y, input_w, 45), border_radius=8)
        border_col = COLOR_ACCENT if self.is_typing else COLOR_BORDER
        pygame.draw.rect(self.screen, border_col, (20, input_y, input_w, 45), 2, border_radius=8)

        if self.is_typing:
            display = self.user_message + "_"
            inp_color = COLOR_TEXT
        elif self.is_listening:
            display = "聆聽中..."
            inp_color = COLOR_PINK
        elif self.is_thinking:
            display = "思考中..."
            inp_color = (255, 200, 0)
        else:
            display = "TAB 輸入 | 空白鍵語音"
            inp_color = COLOR_DIM

        lbl = self.font.render(display, True, inp_color)
        self.screen.blit(lbl, (30, input_y + 12))

        mic_rect = pygame.Rect(self.width - 55, input_y + 2, 40, 40)
        mic_color = COLOR_PINK if self.is_listening else COLOR_BORDER
        pygame.draw.rect(self.screen, mic_color, mic_rect, border_radius=6)
        cx, cy = mic_rect.centerx, mic_rect.centery
        pygame.draw.rect(self.screen, COLOR_TEXT, (cx - 3, cy - 8, 6, 11), border_radius=3)
        pygame.draw.arc(self.screen, COLOR_TEXT, (cx - 6, cy - 3, 12, 10), math.pi, 2 * math.pi, 2)
        pygame.draw.line(self.screen, COLOR_TEXT, (cx, cy + 7), (cx, cy + 10), 2)
        pygame.draw.line(self.screen, COLOR_TEXT, (cx - 4, cy + 10), (cx + 4, cy + 10), 2)

        pygame.display.flip()

    def _wrap_text(self, text, max_width):
        lines = []
        for paragraph in text.split("\n"):
            if not paragraph:
                lines.append("")
                continue
            current = ""
            for char in paragraph:
                test = current + char
                if self.font_response.size(test)[0] > max_width:
                    lines.append(current)
                    current = char
                else:
                    current = test
            if current:
                lines.append(current)
        return lines

    def run(self):
        running = True
        visible = self.config.get("frontend_visible", False)
        was_visible = visible

        if not visible:
            os.environ["SDL_VIDEO_WINDOW_POS"] = "-10000,-10000"
            pygame.display.set_mode((self.width, self.height), pygame.NOFRAME)

        while running:
            self.face_dt = self.clock.tick(30)
            self._reload_config()

            visible = self.config.get("frontend_visible", False)
            if visible != was_visible:
                if visible:
                    os.environ["SDL_VIDEO_WINDOW_POS"] = f"{self.x},{self.y}"
                    pygame.display.set_mode((self.width, self.height), pygame.NOFRAME)
                else:
                    os.environ["SDL_VIDEO_WINDOW_POS"] = "-10000,-10000"
                    pygame.display.set_mode((self.width, self.height), pygame.NOFRAME)
                was_visible = visible

            self._process_face()

            for event in pygame.event.get():
                if event.type == pygame.ACTIVEEVENT and hasattr(event, 'state') and event.state == 6:
                    pass
                if not self._handle_event(event):
                    running = False

            self._process_responses()
            if visible:
                self._draw()

        if self.cap:
            self.cap.release()
        pygame.quit()


if __name__ == "__main__":
    app = FrontendApp()
    app.run()
