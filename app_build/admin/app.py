import pygame
import sys
import os
import time
import cv2

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core.storage import load_config, save_config, get_conversations, clear_conversations
from core.brain import AIBrain, PROVIDER_MODELS
from core.face_detector import FaceRecognizer

pygame.init()

COLOR_BG = (18, 18, 24)
COLOR_PANEL = (28, 28, 38)
COLOR_BORDER = (50, 50, 65)
COLOR_TEXT = (220, 235, 255)
COLOR_DIM = (120, 130, 150)
COLOR_ACCENT = (0, 200, 255)
COLOR_PINK = (255, 0, 128)
COLOR_GREEN = (0, 220, 120)
COLOR_RED = (255, 80, 80)
COLOR_INPUT_BG = (22, 22, 30)
COLOR_HOVER = (40, 40, 55)
COLOR_DROPDOWN = (35, 35, 48)

PROVIDER_LABELS = {
    "gemini": "Google Gemini",
    "openai": "OpenAI",
    "local": "本地端 (OpenAI 相容)",
    "openrouter": "OpenRouter",
}


class Dropdown:
    def __init__(self, x, y, w, h, options, selected, font):
        self.rect = pygame.Rect(x, y, w, h)
        self.options = options
        self.selected = selected
        self.font = font
        self.is_open = False
        self.hover_idx = -1

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            if self.rect.collidepoint(mx, my):
                self.is_open = not self.is_open
                return "toggle"
            elif self.is_open:
                for i, opt in enumerate(self.options):
                    opt_rect = pygame.Rect(self.rect.x, self.rect.bottom + i * self.rect.h, self.rect.w, self.rect.h)
                    if opt_rect.collidepoint(mx, my):
                        self.selected = opt
                        self.is_open = False
                        return opt
                total_h = len(self.options) * self.rect.h
                dropdown_area = pygame.Rect(self.rect.x, self.rect.bottom, self.rect.w, total_h)
                if dropdown_area.collidepoint(mx, my):
                    self.is_open = False
                    return "close"
                self.is_open = False
        return None

    def update_hover(self, pos):
        self.hover_idx = -1
        if self.is_open:
            mx, my = pos
            for i in range(len(self.options)):
                opt_rect = pygame.Rect(self.rect.x, self.rect.bottom + i * self.rect.h, self.rect.w, self.rect.h)
                if opt_rect.collidepoint(mx, my):
                    self.hover_idx = i
                    break

    def draw(self, surface):
        mx, my = pygame.mouse.get_pos()
        hover = self.rect.collidepoint(mx, my) and not self.is_open
        bg = COLOR_HOVER if hover else COLOR_PANEL
        pygame.draw.rect(surface, bg, self.rect, border_radius=4)
        pygame.draw.rect(surface, COLOR_BORDER, self.rect, 1, border_radius=4)

        display = self.selected if self.selected else "(none)"
        lbl = self.font.render(display, True, COLOR_TEXT)
        tx = self.rect.x + 8
        ty = self.rect.y + self.rect.h // 2 - lbl.get_height() // 2
        surface.blit(lbl, (tx, ty))

        arrow_x = self.rect.right - 16
        arrow_y = self.rect.centery
        if self.is_open:
            pygame.draw.polygon(surface, COLOR_DIM, [(arrow_x - 4, arrow_y - 2), (arrow_x + 4, arrow_y - 2), (arrow_x, arrow_y + 3)])
        else:
            pygame.draw.polygon(surface, COLOR_DIM, [(arrow_x - 4, arrow_y + 2), (arrow_x + 4, arrow_y + 2), (arrow_x, arrow_y - 3)])

    def draw_options(self, surface):
        if not self.is_open:
            return
        for i, opt in enumerate(self.options):
            opt_rect = pygame.Rect(self.rect.x, self.rect.bottom + i * self.rect.h, self.rect.w, self.rect.h)
            opt_bg = COLOR_HOVER if i == self.hover_idx else COLOR_DROPDOWN
            pygame.draw.rect(surface, opt_bg, opt_rect)
            pygame.draw.rect(surface, COLOR_BORDER, opt_rect, 1)
            opt_lbl = self.font.render(opt, True, COLOR_TEXT)
            surface.blit(opt_lbl, (opt_rect.x + 8, opt_rect.y + self.rect.h // 2 - opt_lbl.get_height() // 2))


class AdminApp:
    def __init__(self):
        self.width = 1100
        self.height = 700
        self.screen = pygame.display.set_mode((self.width, self.height), pygame.RESIZABLE)
        pygame.display.set_caption("AI 陪伴機器人 - 管理後台")
        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("Microsoft JhengHei", 15)
        self.font_title = pygame.font.SysFont("Microsoft JhengHei", 17, bold=True)
        self.font_small = pygame.font.SysFont("Microsoft JhengHei", 12)
        self.font_log = pygame.font.SysFont("Consolas", 13)

        self.config = load_config()
        self.conversations = []
        self.scroll_offset = 0
        self.log_refresh_timer = 0

        self.brain = AIBrain(
            provider=self.config.get("ai_provider", "mock"),
            api_key=self.config.get("ai_api_key", ""),
            model_name=self.config.get("ai_model", "gemini-2.5-flash"),
            base_url=self.config.get("ai_base_url", ""),
        )
        self.face_recognizer = FaceRecognizer()
        self.face_users = self.face_recognizer.get_known_users()
        self.face_scroll = 0

        self.user_message = ""
        self.is_typing = False
        self.typing_target = None
        self.test_result = ""
        self.test_timer = 0
        self.test_testing = False

        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            self.cap = None

        self._build_ui()

    def _build_ui(self):
        lx = 20
        ly = 65
        lw = 120
        vw = 300
        gap = 32

        provider_opts = [PROVIDER_LABELS.get(p, p) for p in ["gemini", "openai", "local", "openrouter"]]
        cur_provider = self.config.get("ai_provider", "gemini")
        cur_provider_label = PROVIDER_LABELS.get(cur_provider, cur_provider)

        self.provider_dd = Dropdown(lx + lw, ly, vw, 28, provider_opts, cur_provider_label, self.font)

        self.fields = {}
        field_defs = [
            ("ai_model", "模型名稱", lx + lw, ly + gap, vw),
            ("ai_api_key", "API 金鑰", lx + lw, ly + gap * 2, vw),
            ("ai_base_url", "網址 (Base URL)", lx + lw, ly + gap * 3, vw),
        ]
        for key, label, fx, fy, fw in field_defs:
            self.fields[key] = {"label": label, "rect": pygame.Rect(fx, fy, fw, 28)}

        self.toggles = {}
        toggle_defs = [
            ("voice_female", "語音性別", lx + lw, ly + gap * 4),
            ("mirror_tracking", "鏡像追蹤", lx + lw, ly + gap * 5),
            ("show_camera", "顯示鏡頭", lx + lw, ly + gap * 6),
            ("frontend_visible", "顯示前台", lx + lw, ly + gap * 7),
            ("frontend_always_on_top", "視窗置頂", lx + lw, ly + gap * 8),
        ]
        for key, label, tx, ty in toggle_defs:
            self.toggles[key] = {"label": label, "rect": pygame.Rect(tx, ty, vw, 28)}

        btn_y = ly + gap * 9 + 5
        self.btn_test = pygame.Rect(lx + lw, btn_y, 95, 28)
        self.btn_clear = pygame.Rect(lx + lw + 105, btn_y, 95, 28)

        cam_w = 320
        cam_h = 240
        self.cam_area = pygame.Rect(lx, btn_y + 45, cam_w, cam_h)

        self.face_area = pygame.Rect(lx + cam_w + 20, btn_y + 45, 260, cam_h)
        self.face_delete_btns = []

        log_x = lx + cam_w + 20 + 280
        log_w = max(300, self.width - log_x - 20)
        log_h = cam_h
        self.log_area = pygame.Rect(log_x, btn_y + 45, log_w, log_h)

    def _recalc_layout(self):
        lx = 20
        ly = 65
        lw = 120
        vw = min(300, self.width - lx - lw - 30)
        gap = 32

        self.provider_dd.rect = pygame.Rect(lx + lw, ly, vw, 28)

        for i, (key, field) in enumerate(self.fields.items()):
            field["rect"] = pygame.Rect(lx + lw, ly + gap * (i + 1), vw, 28)

        for i, (key, toggle) in enumerate(self.toggles.items()):
            toggle["rect"] = pygame.Rect(lx + lw, ly + gap * (i + 4), vw, 28)

        btn_y = ly + gap * 9 + 5
        self.btn_test = pygame.Rect(lx + lw, btn_y, 95, 28)
        self.btn_clear = pygame.Rect(lx + lw + 105, btn_y, 95, 28)

        cam_w = min(320, self.width // 3 - 20)
        cam_h = min(240, self.height - btn_y - 80)
        self.cam_area = pygame.Rect(lx, btn_y + 45, cam_w, cam_h)

        face_x = lx + cam_w + 20
        face_w = min(260, self.width - face_x - 20)
        self.face_area = pygame.Rect(face_x, btn_y + 45, face_w, cam_h)

        log_x = face_x + face_w + 20
        log_w = max(200, self.width - log_x - 20)
        self.log_area = pygame.Rect(log_x, btn_y + 45, log_w, cam_h)

    def _toggle_config(self, key):
        if key == "voice_female":
            self.config["voice_gender"] = "Male" if self.config.get("voice_gender") == "Female" else "Female"
        else:
            self.config[key] = not self.config.get(key, False)
        save_config(self.config)

    def _handle_event(self, event):
        if event.type == pygame.QUIT:
            return False

        if event.type == pygame.VIDEORESIZE:
            self.width = event.w
            self.height = event.h
            self._recalc_layout()

        if event.type == pygame.KEYDOWN:
            if self.is_typing:
                if event.key == pygame.K_ESCAPE:
                    self.is_typing = False
                    self.typing_target = None
                    self.user_message = ""
                    pygame.key.stop_text_input()
                elif event.key == pygame.K_BACKSPACE:
                    self.user_message = self.user_message[:-1]
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self._submit_input()
                elif event.key == pygame.K_v and pygame.key.get_mods() & pygame.KMOD_CTRL:
                    try:
                        clip = pygame.scrap.get_text()
                        if clip:
                            self.user_message += clip
                    except Exception:
                        pass
                return True
            if event.key == pygame.K_ESCAPE:
                return False

        if event.type == pygame.TEXTINPUT and self.is_typing:
            self.user_message += event.text
            return True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos

            pr = self.provider_dd.handle_event(event)
            if pr and pr not in ("toggle", "close"):
                reverse_labels = {v: k for k, v in PROVIDER_LABELS.items()}
                provider_key = reverse_labels.get(pr, pr)
                self.config["ai_provider"] = provider_key
                if provider_key == "local" and not self.config.get("ai_base_url"):
                    self.config["ai_base_url"] = "http://localhost:11434/v1"
                save_config(self.config)
                self._reinit_brain()
                return True
            elif pr in ("toggle", "close"):
                return True

            if self.btn_test.collidepoint(mx, my):
                self._test_connection()
                return True

            if self.btn_clear.collidepoint(mx, my):
                clear_conversations()
                self.conversations = []
                self.scroll_offset = 0
                return True

            for del_rect, name in self.face_delete_btns:
                if del_rect.collidepoint(mx, my):
                    self.face_recognizer.delete_user(name)
                    self.face_users = self.face_recognizer.get_known_users()
                    return True

            for key, field in self.fields.items():
                if field["rect"].collidepoint(mx, my):
                    self.is_typing = True
                    self.typing_target = key
                    self.user_message = self.config.get(key, "")
                    pygame.key.start_text_input()
                    return True

            for key, toggle in self.toggles.items():
                if toggle["rect"].collidepoint(mx, my):
                    self._toggle_config(key)
                    return True

        if event.type == pygame.MOUSEWHEEL:
            self.scroll_offset = max(0, self.scroll_offset - event.y * 30)
            return True

        return True

    def _reinit_brain(self):
        self.brain.set_provider(
            self.config.get("ai_provider", "mock"),
            api_key=self.config.get("ai_api_key", ""),
            model_name=self.config.get("ai_model", ""),
            base_url=self.config.get("ai_base_url", ""),
        )

    def _submit_input(self):
        if self.typing_target:
            self.config[self.typing_target] = self.user_message
            save_config(self.config)
            self._reinit_brain()
        self.is_typing = False
        self.typing_target = None
        self.user_message = ""
        pygame.key.stop_text_input()

    def _test_connection(self):
        self.test_result = "測試中..."
        self.test_timer = time.time()
        self.test_testing = True

        def do_test():
            try:
                self._reinit_brain()
                result = self.brain.query(prompt="用5個字打招呼")
                if result.get("response"):
                    self.test_result = f"連線成功: {result['response'][:40]}"
                else:
                    self.test_result = "失敗: 無回應"
            except Exception as e:
                self.test_result = f"錯誤: {str(e)[:50]}"
            self.test_testing = False
            self.test_timer = time.time()

        import threading
        threading.Thread(target=do_test, daemon=True).start()

    def _refresh_log(self):
        self.conversations = get_conversations(limit=200)

    def _draw(self):
        self.screen.fill(COLOR_BG)

        title = self.font_title.render("AI 陪伴機器人 - 管理後台", True, COLOR_ACCENT)
        self.screen.blit(title, (20, 12))

        status_color = COLOR_GREEN if self.brain.mode != "mock" else COLOR_RED
        status_text = f"AI: {self.brain.mode.upper()} | 模型: {self.config.get('ai_model', '?')}"
        lbl_status = self.font_small.render(status_text, True, status_color)
        self.screen.blit(lbl_status, (20, 35))

        self._draw_settings()
        self._draw_cam()
        self._draw_face_panel()
        self._draw_log()

        self.provider_dd.draw(self.screen)
        self.provider_dd.draw_options(self.screen)

        if self.test_result:
            result_color = COLOR_GREEN if "連線成功" in self.test_result else (COLOR_PINK if "測試中" in self.test_result else COLOR_RED)
            result_bg = (20, 40, 30) if "連線成功" in self.test_result else (40, 20, 20) if "錯誤" in self.test_result else COLOR_PANEL
            result_rect = pygame.Rect(20, self.height - 45, min(500, self.width - 40), 30)
            pygame.draw.rect(self.screen, result_bg, result_rect, border_radius=4)
            pygame.draw.rect(self.screen, result_color, result_rect, 1, border_radius=4)
            lbl = self.font.render(self.test_result, True, result_color)
            self.screen.blit(lbl, (result_rect.x + 10, result_rect.y + 6))

        pygame.display.flip()

    def _draw_settings(self):
        lx = 20
        ly = 55

        section_title = self.font_title.render("設定", True, COLOR_TEXT)
        self.screen.blit(section_title, (lx, ly))

        lbl = self.font.render("AI 供應商", True, COLOR_DIM)
        self.screen.blit(lbl, (lx, self.provider_dd.rect.y + 5))

        for key, field in self.fields.items():
            lbl = self.font.render(field["label"], True, COLOR_DIM)
            self.screen.blit(lbl, (lx, field["rect"].y + 5))

            mx, my = pygame.mouse.get_pos()
            hover = field["rect"].collidepoint(mx, my)
            bg = COLOR_HOVER if hover else COLOR_PANEL
            pygame.draw.rect(self.screen, bg, field["rect"], border_radius=4)
            pygame.draw.rect(self.screen, COLOR_BORDER, field["rect"], 1, border_radius=4)

            raw = self.config.get(key, "")
            if self.is_typing and self.typing_target == key:
                display = self.user_message + "_"
                val_color = COLOR_TEXT
            elif key == "ai_api_key":
                if raw:
                    display = "*" * min(len(raw), 12) + ("..." if len(raw) > 12 else "")
                    val_color = COLOR_GREEN
                else:
                    display = "點擊設定"
                    val_color = COLOR_PINK
            elif key == "ai_model":
                display = raw if raw else "輸入模型名稱"
                val_color = COLOR_ACCENT if raw else COLOR_DIM
            elif key == "ai_base_url":
                if raw:
                    display = raw if len(raw) < 22 else "..." + raw[-19:]
                    val_color = COLOR_ACCENT
                else:
                    display = "(預設)"
                    val_color = COLOR_DIM
            else:
                display = raw
                val_color = COLOR_TEXT

            lbl_val = self.font.render(display, True, val_color)
            max_text_w = field["rect"].w - 16
            if lbl_val.get_width() > max_text_w:
                while len(display) > 3 and self.font.render("..." + display, True, val_color).get_width() > max_text_w:
                    display = display[1:]
                display = "..." + display
                lbl_val = self.font.render(display, True, val_color)
            tx = field["rect"].x + 8
            ty = field["rect"].y + field["rect"].h // 2 - lbl_val.get_height() // 2
            self.screen.blit(lbl_val, (tx, ty))

        for key, toggle in self.toggles.items():
            lbl = self.font.render(toggle["label"], True, COLOR_DIM)
            self.screen.blit(lbl, (lx, toggle["rect"].y + 5))

            mx, my = pygame.mouse.get_pos()
            hover = toggle["rect"].collidepoint(mx, my)

            if key == "voice_female":
                val = self.config.get("voice_gender", "Female") == "Female"
                display = "女聲" if val else "男聲"
            else:
                val = self.config.get(key, False)
                display = "開啟" if val else "關閉"

            val_color = COLOR_GREEN if val else COLOR_RED
            bg = COLOR_HOVER if hover else COLOR_PANEL
            pygame.draw.rect(self.screen, bg, toggle["rect"], border_radius=4)
            pygame.draw.rect(self.screen, COLOR_BORDER, toggle["rect"], 1, border_radius=4)
            lbl_val = self.font.render(display, True, val_color)
            tx = toggle["rect"].x + toggle["rect"].w // 2 - lbl_val.get_width() // 2
            ty = toggle["rect"].y + toggle["rect"].h // 2 - lbl_val.get_height() // 2
            self.screen.blit(lbl_val, (tx, ty))

        mx, my = pygame.mouse.get_pos()
        for btn, label in [(self.btn_test, "測試連線"), (self.btn_clear, "清除記錄")]:
            hover = btn.collidepoint(mx, my)
            bg = COLOR_HOVER if hover else COLOR_PANEL
            pygame.draw.rect(self.screen, bg, btn, border_radius=4)
            pygame.draw.rect(self.screen, COLOR_BORDER, btn, 1, border_radius=4)
            lbl = self.font.render(label, True, COLOR_TEXT)
            self.screen.blit(lbl, (btn.x + btn.w // 2 - lbl.get_width() // 2, btn.y + 5))

    def _draw_cam(self):
        pygame.draw.rect(self.screen, COLOR_PANEL, self.cam_area, border_radius=6)
        pygame.draw.rect(self.screen, COLOR_BORDER, self.cam_area, 1, border_radius=6)

        title = self.font_title.render("鏡頭畫面", True, COLOR_TEXT)
        self.screen.blit(title, (self.cam_area.x + 10, self.cam_area.y + 6))

        if self.cap is None or not self.cap.isOpened():
            lbl = self.font_small.render("無鏡頭", True, COLOR_DIM)
            self.screen.blit(lbl, (self.cam_area.centerx - lbl.get_width() // 2, self.cam_area.centery))
            return

        ret, frame = self.cap.read()
        if not ret:
            lbl = self.font_small.render("無法讀取畫面", True, COLOR_RED)
            self.screen.blit(lbl, (self.cam_area.centerx - lbl.get_width() // 2, self.cam_area.centery))
            return

        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame = cv2.flip(frame, 1)
        max_w = self.cam_area.w - 10
        max_h = self.cam_area.h - 35
        h, w = frame.shape[:2]
        scale = min(max_w / w, max_h / h)
        new_w = int(w * scale)
        new_h = int(h * scale)
        frame = cv2.resize(frame, (new_w, new_h))
        surf = pygame.surfarray.make_surface(frame.swapaxes(0, 1))
        cx = self.cam_area.x + self.cam_area.w // 2 - new_w // 2
        cy = self.cam_area.y + 30 + (max_h - new_h) // 2
        self.screen.blit(surf, (cx, cy))

    def _draw_face_panel(self):
        if self.face_area.h < 40:
            return

        pygame.draw.rect(self.screen, COLOR_PANEL, self.face_area, border_radius=6)
        pygame.draw.rect(self.screen, COLOR_BORDER, self.face_area, 1, border_radius=6)

        title = self.font_title.render("已註冊人臉", True, COLOR_TEXT)
        self.screen.blit(title, (self.face_area.x + 10, self.face_area.y + 6))

        self.face_users = self.face_recognizer.get_known_users()
        self.face_delete_btns = []

        clip_rect = pygame.Rect(
            self.face_area.x + 5,
            self.face_area.y + 28,
            self.face_area.w - 10,
            self.face_area.h - 35,
        )
        self.screen.set_clip(clip_rect)

        y = clip_rect.y - self.face_scroll
        line_h = 26

        for user in self.face_users:
            if y > clip_rect.y - line_h and y < clip_rect.bottom:
                lbl = self.font.render(f"{user['name']} ({user['samples']} 樣本)", True, COLOR_GREEN)
                self.screen.blit(lbl, (clip_rect.x + 5, y + 3))

                del_rect = pygame.Rect(clip_rect.right - 45, y + 2, 38, 20)
                mx, my = pygame.mouse.get_pos()
                hover = del_rect.collidepoint(mx, my)
                bg = COLOR_RED if hover else (60, 40, 40)
                pygame.draw.rect(self.screen, bg, del_rect, border_radius=3)
                del_lbl = self.font_small.render("刪除", True, COLOR_TEXT)
                self.screen.blit(del_lbl, (del_rect.x + 4, del_rect.y + 2))
                self.face_delete_btns.append((del_rect, user["name"]))

            y += line_h

        self.screen.set_clip(None)

        if not self.face_users:
            empty = self.font_small.render("尚未註冊人臉", True, COLOR_DIM)
            self.screen.blit(empty, (clip_rect.x + 10, clip_rect.y + 8))

    def _draw_log(self):
        if self.log_area.w < 50 or self.log_area.h < 50:
            return

        pygame.draw.rect(self.screen, COLOR_PANEL, self.log_area, border_radius=6)
        pygame.draw.rect(self.screen, COLOR_BORDER, self.log_area, 1, border_radius=6)

        log_title = self.font_title.render("對話記錄", True, COLOR_TEXT)
        self.screen.blit(log_title, (self.log_area.x + 10, self.log_area.y + 6))

        clip_rect = pygame.Rect(
            self.log_area.x + 5,
            self.log_area.y + 28,
            self.log_area.w - 10,
            self.log_area.h - 35,
        )
        self.screen.set_clip(clip_rect)

        y = clip_rect.y - self.scroll_offset
        line_h = 22

        for entry in self.conversations:
            if y > clip_rect.y - line_h and y < clip_rect.bottom:
                ts = entry.get("timestamp", "")[-8:]
                role = entry.get("role", "?")
                content = entry.get("content", "")
                emotion = entry.get("emotion")

                role_label = "AI" if role == "ai" else "使用者"
                role_color = COLOR_ACCENT if role == "ai" else COLOR_GREEN
                ts_text = f"[{ts}] "
                lbl_ts = self.font_log.render(ts_text, True, COLOR_DIM)
                lbl_role = self.font_log.render(f"{role_label}: ", True, role_color)

                max_content_w = clip_rect.w - lbl_ts.get_width() - lbl_role.get_width() - 60
                if self.font_log.size(content)[0] > max_content_w:
                    while len(content) > 0 and self.font_log.size(content + "...")[0] > max_content_w:
                        content = content[:-1]
                    content += "..."

                lbl_content = self.font_log.render(content, True, COLOR_TEXT)
                self.screen.blit(lbl_ts, (clip_rect.x, y))
                self.screen.blit(lbl_role, (clip_rect.x + lbl_ts.get_width(), y))
                self.screen.blit(
                    lbl_content, (clip_rect.x + lbl_ts.get_width() + lbl_role.get_width(), y)
                )

                if emotion:
                    ecol = {"happy": COLOR_GREEN, "sad": COLOR_RED, "thinking": (255, 200, 0)}.get(emotion, COLOR_DIM)
                    lbl_emo = self.font_log.render(f"({emotion})", True, ecol)
                    ex = clip_rect.x + lbl_ts.get_width() + lbl_role.get_width() + lbl_content.get_width() + 5
                    self.screen.blit(lbl_emo, (ex, y))

            y += line_h

        self.screen.set_clip(None)

        if not self.conversations:
            empty = self.font.render("尚無對話記錄", True, COLOR_DIM)
            self.screen.blit(empty, (clip_rect.x + 10, clip_rect.y + 15))

    def run(self):
        running = True
        self._recalc_layout()
        while running:
            self.log_refresh_timer += self.clock.tick(30)
            if self.log_refresh_timer > 1000:
                self._refresh_log()
                self.log_refresh_timer = 0

            self.provider_dd.update_hover(pygame.mouse.get_pos())

            for event in pygame.event.get():
                if not self._handle_event(event):
                    running = False

            self._draw()

        if self.cap:
            self.cap.release()
        pygame.quit()


if __name__ == "__main__":
    app = AdminApp()
    app.run()
