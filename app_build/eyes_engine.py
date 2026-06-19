import pygame
import random
import math

# Color Palette
COLOR_BG = (13, 13, 17)        # Dark carbon graphite
COLOR_GRID = (25, 25, 35)      # Grid line color
COLOR_EYE_NEON = (0, 240, 255)   # Neon cyan
COLOR_EYE_GLOW = (0, 150, 200, 50)  # Lower opacity neon cyan
COLOR_EYE_LISTEN = (255, 0, 128)  # Cyber pink for listening state
COLOR_EYE_LISTEN_GLOW = (200, 0, 100, 50)
COLOR_PUPIL = (10, 10, 15)     # Dark pupil
COLOR_TEXT = (220, 240, 255)   # Light cyan/blue text
COLOR_BORDER = (40, 40, 55)    # Panel borders
COLOR_ACCENT = (255, 0, 128)   # Cyber pink accent
COLOR_INPUT_BG = (20, 20, 28)  # Text input background
COLOR_HOVER = (30, 30, 42)     # High-tech panel hover color

class SingleEye:
    def __init__(self, is_left=True, width=160, height=160):
        self.is_left = is_left
        self.width = width
        self.height = height
        
        # Pupil tracking (ranges from -1.0 to 1.0)
        self.target_pupil_x = 0.0
        self.target_pupil_y = 0.0
        self.current_pupil_x = 0.0
        self.current_pupil_y = 0.0
        self.lerp_speed = 0.12  # Saccade speed
        
        # Blink animation state
        self.blink_progress = 0.0  # 0.0 = fully open, 1.0 = fully closed
        self.is_blinking = False
        self.blink_timer = 0
        self.blink_duration = 200  # ms
        
        # Thinking animation state (for idle eyes drift)
        self.drift_angle = 0.0
        
        # Pulse animation state for listening
        self.pulse_timer = 0.0
        
    def update_size(self, width, height):
        self.width = width
        self.height = height

    def update(self, dt, target_x, target_y, emotion, is_thinking, is_listening):
        if is_listening:
            self.pulse_timer += 0.008 * dt
        else:
            self.pulse_timer = 0.0

        # 1. Update Pupils
        if is_thinking:
            self.drift_angle += 0.005 * dt
            self.target_pupil_x = 0.3 * math.cos(self.drift_angle)
            self.target_pupil_y = -0.4 + 0.1 * math.sin(self.drift_angle)
        elif is_listening:
            self.drift_angle += 0.003 * dt
            self.target_pupil_x = 0.1 * math.sin(self.drift_angle)
            self.target_pupil_y = 0.1 * math.cos(self.drift_angle)
        elif target_x is not None and target_y is not None:
            self.target_pupil_x = target_x
            self.target_pupil_y = target_y
        else:
            self.drift_angle += 0.001 * dt
            self.target_pupil_x = 0.15 * math.cos(self.drift_angle)
            self.target_pupil_y = 0.05 * math.sin(self.drift_angle * 0.7)

        self.current_pupil_x += (self.target_pupil_x - self.current_pupil_x) * self.lerp_speed
        self.current_pupil_y += (self.target_pupil_y - self.current_pupil_y) * self.lerp_speed

        # 2. Update Blinking
        if self.is_blinking:
            self.blink_timer += dt
            half_dur = self.blink_duration / 2.0
            if self.blink_timer < half_dur:
                self.blink_progress = self.blink_timer / half_dur
            elif self.blink_timer < self.blink_duration:
                self.blink_progress = 1.0 - ((self.blink_timer - half_dur) / half_dur)
            else:
                self.blink_progress = 0.0
                self.is_blinking = False
                self.blink_timer = 0
        else:
            if random.random() < 0.002 * (dt / 16.0):
                self.is_blinking = True
                self.blink_timer = 0

    def draw(self, emotion, is_listening):
        scale = 1.0
        if is_listening:
            scale = 1.0 + 0.1 * math.sin(self.pulse_timer)
            
        w = int(self.width * scale)
        h = int(self.height * scale)
        
        eye_surface = pygame.Surface((w, h), pygame.SRCALPHA)
        cx, cy = w // 2, h // 2
        
        eye_color = COLOR_EYE_LISTEN if is_listening else COLOR_EYE_NEON
        glow_color = COLOR_EYE_LISTEN_GLOW if is_listening else COLOR_EYE_GLOW

        current_height = h * (1.0 - self.blink_progress)
        if self.blink_progress > 0.95:
            line_thickness = max(2, int(w * 0.05))
            pygame.draw.line(eye_surface, eye_color, (cx - w//3, cy), (cx + w//3, cy), line_thickness)
            return eye_surface

        # Render eye shapes based on emotion
        if emotion == "happy":
            rect = pygame.Rect(cx - w//3, cy - h//3, w * 2//3, h * 2//3)
            pygame.draw.arc(eye_surface, eye_color, rect, 0.1, math.pi - 0.1, int(w * 0.15))
            pygame.draw.arc(eye_surface, glow_color, rect.inflate(10, 10), 0.1, math.pi - 0.1, int(w * 0.2))
            
        elif emotion == "sad":
            temp_surf = pygame.Surface((w, h), pygame.SRCALPHA)
            sclera_rect = pygame.Rect(cx - w//3, cy - h//4, w * 2//3, h // 2)
            pygame.draw.ellipse(temp_surf, eye_color, sclera_rect)
            
            px = cx + self.current_pupil_x * (w * 0.15)
            py = cy + self.current_pupil_y * (h * 0.12) + (h * 0.05)
            pygame.draw.circle(temp_surf, COLOR_PUPIL, (int(px), int(py)), int(w * 0.15))
            
            angle = -15 if self.is_left else 15
            rotated_surf = pygame.transform.rotate(temp_surf, angle)
            rot_rect = rotated_surf.get_rect(center=(cx, cy))
            
            if current_height < h:
                scaled_surf = pygame.transform.scale(rotated_surf, (rot_rect.width, max(2, int(rot_rect.height * (current_height/h)))))
                rot_rect = scaled_surf.get_rect(center=(cx, cy))
                eye_surface.blit(scaled_surf, rot_rect.topleft)
            else:
                eye_surface.blit(rotated_surf, rot_rect.topleft)
                
        elif emotion == "thinking":
            sclera_h = int(current_height * 0.5)
            sclera_rect = pygame.Rect(cx - w//3, cy - sclera_h//2, w * 2//3, sclera_h)
            
            pygame.draw.ellipse(eye_surface, glow_color, sclera_rect.inflate(12, 12))
            pygame.draw.ellipse(eye_surface, eye_color, sclera_rect)
            
            px = cx + self.current_pupil_x * (w * 0.2)
            py = cy + self.current_pupil_y * (sclera_h * 0.3)
            pygame.draw.circle(eye_surface, COLOR_PUPIL, (int(px), int(py)), int(w * 0.12))
            
        else: # "neutral"
            sclera_rect = pygame.Rect(cx - w//3, cy - int(current_height)//3, w * 2//3, int(current_height) * 2//3)
            
            pygame.draw.ellipse(eye_surface, glow_color, sclera_rect.inflate(14, 14))
            pygame.draw.ellipse(eye_surface, eye_color, sclera_rect)
            
            px = cx + self.current_pupil_x * (w * 0.22)
            py = cy + self.current_pupil_y * (current_height * 0.22)
            pygame.draw.circle(eye_surface, COLOR_PUPIL, (int(px), int(py)), int(w * 0.16))
            
        return eye_surface


class RobotEyes:
    def __init__(self, width=1024, height=600):
        pygame.init()
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        pygame.display.set_caption("Companion Robot Eye-Core v1.3")
        
        self.clock = pygame.time.Clock()
        
        self.eye_w = max(80, min(300, int(self.width * 0.18)))
        self.eye_h = self.eye_w
        self.left_eye = SingleEye(is_left=True, width=self.eye_w, height=self.eye_h)
        self.right_eye = SingleEye(is_left=False, width=self.eye_w, height=self.eye_h)
        
        # States
        self.emotion = "neutral"
        self.robot_response = "你好！我是陪伴機器人。點擊麥克風或按空白鍵語音對話，按 TAB 鍵打字。"
        self.user_message = ""
        self.is_typing = False
        self.is_thinking = False
        self.is_listening = False
        
        # New key entering state
        self.entering_api_key = False
        
        # System settings for top status bar
        self.ai_online = False
        self.webcam_active = False
        self.voice_gender = "Female"
        self.mirror_tracking = False
        self.show_camera_view = True
        
        # Dynamic top bar button panel regions
        self.panel_ai = pygame.Rect(0, 0, 0, 0)
        self.panel_cam = pygame.Rect(0, 0, 0, 0)
        self.panel_voice = pygame.Rect(0, 0, 0, 0)
        self.panel_mirror = pygame.Rect(0, 0, 0, 0)
        self.update_top_panels()
        
        # Mic button
        self.mic_rect = pygame.Rect(0, 0, 0, 0)
        self.update_mic_rect()
        
        self.load_fonts()

    def load_fonts(self):
        try:
            self.font_sys = pygame.font.SysFont("Microsoft JhengHei", 20)
            self.font_title = pygame.font.SysFont("Segoe UI", 16)
            self.font_response = pygame.font.SysFont("Microsoft JhengHei", 24)
        except Exception:
            self.font_sys = pygame.font.Font(None, 24)
            self.font_title = pygame.font.Font(None, 20)
            self.font_response = pygame.font.Font(None, 28)

    def handle_resize(self, width, height):
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        
        self.eye_w = max(80, min(300, int(self.width * 0.18)))
        self.eye_h = self.eye_w
        self.left_eye.update_size(self.eye_w, self.eye_h)
        self.right_eye.update_size(self.eye_w, self.eye_h)
        
        self.update_mic_rect()
        self.update_top_panels()
        self.load_fonts()

    def update_mic_rect(self):
        self.mic_rect = pygame.Rect(self.width - 75, self.height - 70, 40, 40)

    def update_top_panels(self):
        w_title = int(self.width * 0.25)
        w_ai = int(self.width * 0.22)
        w_cam = int(self.width * 0.20)
        w_voice = int(self.width * 0.18)
        w_mirror = self.width - w_title - w_ai - w_cam - w_voice
        
        self.panel_ai = pygame.Rect(w_title, 0, w_ai, 40)
        self.panel_cam = pygame.Rect(w_title + w_ai, 0, w_cam, 40)
        self.panel_voice = pygame.Rect(w_title + w_ai + w_cam, 0, w_voice, 40)
        self.panel_mirror = pygame.Rect(w_title + w_ai + w_cam + w_voice, 0, w_mirror, 40)

    def set_emotion(self, emotion):
        valid_emotions = ["neutral", "happy", "sad", "thinking"]
        if emotion in valid_emotions:
            self.emotion = emotion
            if emotion == "thinking":
                self.is_thinking = True
            else:
                self.is_thinking = False
        else:
            self.emotion = "neutral"

    def set_thinking(self, is_thinking):
        self.is_thinking = is_thinking
        if is_thinking:
            self.emotion = "thinking"
        else:
            self.emotion = "neutral"

    def set_listening(self, is_listening):
        self.is_listening = is_listening
        if not is_listening and self.emotion == "thinking":
            pass
        elif not is_listening:
            self.emotion = "neutral"

    def update(self, face_offset_x, face_offset_y):
        dt = self.clock.tick(60)
        self.left_eye.update(dt, face_offset_x, face_offset_y, self.emotion, self.is_thinking, self.is_listening)
        self.right_eye.update(dt, face_offset_x, face_offset_y, self.emotion, self.is_thinking, self.is_listening)

    def draw_grid(self):
        grid_size = 40
        for x in range(0, self.width, grid_size):
            pygame.draw.line(self.screen, COLOR_GRID, (x, 0), (x, self.height), 1)
        for y in range(0, self.height, grid_size):
            pygame.draw.line(self.screen, COLOR_GRID, (0, y), (self.width, y), 1)

    def draw_microphone_icon(self, surface, rect, is_active):
        bg_col = COLOR_ACCENT if is_active else COLOR_BORDER
        pygame.draw.rect(surface, bg_col, rect, border_radius=6)
        
        center_x = rect.centerx
        center_y = rect.centery
        mic_color = COLOR_TEXT
        
        capsule_rect = pygame.Rect(center_x - 4, center_y - 10, 8, 14)
        pygame.draw.rect(surface, mic_color, capsule_rect, border_radius=4)
        
        pygame.draw.arc(surface, mic_color, (center_x - 7, center_y - 5, 14, 12), math.pi, 2 * math.pi, 2)
        pygame.draw.line(surface, mic_color, (center_x, center_y + 7), (center_x, center_y + 11), 2)
        pygame.draw.line(surface, mic_color, (center_x - 5, center_y + 11), (center_x + 5, center_y + 11), 2)

    def draw_dashboard(self, face_detected):
        # 1. Base top bar background
        pygame.draw.rect(self.screen, COLOR_BG, (0, 0, self.width, 40))
        pygame.draw.line(self.screen, COLOR_BORDER, (0, 40), (self.width, 40), 2)
        
        # Get current mouse position for hover highlights
        m_pos = pygame.mouse.get_pos()
        is_typing = self.is_typing
        
        # Title Segment (Non-clickable)
        lbl_title = self.font_title.render("ROBOT COMPANION v1.3", True, COLOR_EYE_LISTEN if self.is_listening else COLOR_EYE_NEON)
        self.screen.blit(lbl_title, (20, 10))
        
        # Panel 1: AI Connection Status
        if self.panel_ai.collidepoint(m_pos) and not is_typing:
            pygame.draw.rect(self.screen, COLOR_HOVER, self.panel_ai)
        ai_txt = "AI: ONLINE (GEMINI)" if self.ai_online else "AI: OFFLINE (CLICK TO SET)"
        ai_col = COLOR_EYE_NEON if self.ai_online else COLOR_ACCENT
        lbl_ai = self.font_title.render(ai_txt, True, ai_col)
        self.screen.blit(lbl_ai, (self.panel_ai.centerx - lbl_ai.get_width()//2, 10))
        pygame.draw.line(self.screen, COLOR_BORDER, (self.panel_ai.left, 0), (self.panel_ai.left, 40), 1)

        # Panel 2: Camera Status
        if self.panel_cam.collidepoint(m_pos) and not is_typing:
            pygame.draw.rect(self.screen, COLOR_HOVER, self.panel_cam)
        cam_txt = f"CAM: ACTIVE ({'SHOW' if self.show_camera_view else 'HIDE'})" if self.webcam_active else "CAM: INACTIVE"
        cam_col = COLOR_EYE_NEON if self.webcam_active else COLOR_ACCENT
        lbl_cam = self.font_title.render(cam_txt, True, cam_col)
        self.screen.blit(lbl_cam, (self.panel_cam.centerx - lbl_cam.get_width()//2, 10))
        pygame.draw.line(self.screen, COLOR_BORDER, (self.panel_cam.left, 0), (self.panel_cam.left, 40), 1)

        # Panel 3: Voice Gender Choice
        if self.panel_voice.collidepoint(m_pos) and not is_typing:
            pygame.draw.rect(self.screen, COLOR_HOVER, self.panel_voice)
        voice_txt = f"VOICE: {self.voice_gender.upper()} (V)"
        voice_col = COLOR_EYE_LISTEN if self.voice_gender == "Female" else COLOR_EYE_NEON
        lbl_voice = self.font_title.render(voice_txt, True, voice_col)
        self.screen.blit(lbl_voice, (self.panel_voice.centerx - lbl_voice.get_width()//2, 10))
        pygame.draw.line(self.screen, COLOR_BORDER, (self.panel_voice.left, 0), (self.panel_voice.left, 40), 1)

        # Panel 4: Mirror Direction
        if self.panel_mirror.collidepoint(m_pos) and not is_typing:
            pygame.draw.rect(self.screen, COLOR_HOVER, self.panel_mirror)
        mir_txt = f"MIRROR: {'ON' if self.mirror_tracking else 'OFF'} (M)"
        mir_col = COLOR_EYE_NEON if self.mirror_tracking else COLOR_TEXT
        lbl_mir = self.font_title.render(mir_txt, True, mir_col)
        self.screen.blit(lbl_mir, (self.panel_mirror.centerx - lbl_mir.get_width()//2, 10))
        pygame.draw.line(self.screen, COLOR_BORDER, (self.panel_mirror.left, 0), (self.panel_mirror.left, 40), 1)

        # Bottom Response Panel
        panel_y = self.height - 180
        pygame.draw.rect(self.screen, COLOR_INPUT_BG, (20, panel_y, self.width - 40, 90), border_radius=10)
        pygame.draw.rect(self.screen, COLOR_BORDER, (20, panel_y, self.width - 40, 90), 2, border_radius=10)
        
        max_width = self.width - 80
        lines = []
        is_chinese = any('\u4e00' <= char <= '\u9fff' for char in self.robot_response)
        
        if is_chinese:
            chars_per_line = max(10, int(max_width // 15))
            for i in range(0, len(self.robot_response), chars_per_line):
                lines.append(self.robot_response[i:i+chars_per_line])
        else:
            words = self.robot_response.split(" ")
            current_line = ""
            for word in words:
                test_line = current_line + " " + word if current_line else word
                if self.font_response.size(test_line)[0] < max_width:
                    current_line = test_line
                else:
                    lines.append(current_line)
                    current_line = word
            if current_line:
                lines.append(current_line)

        for idx, line in enumerate(lines[:2]):
            lbl_resp = self.font_response.render(line, True, COLOR_TEXT)
            self.screen.blit(lbl_resp, (40, panel_y + 10 + idx * 30))

        # Bottom text input field
        input_w = self.width - 40 - 60
        pygame.draw.rect(self.screen, COLOR_INPUT_BG, (20, self.height - 75, input_w, 50), border_radius=8)
        
        input_border_color = COLOR_EYE_NEON if self.is_typing else COLOR_BORDER
        pygame.draw.rect(self.screen, input_border_color, (20, self.height - 75, input_w, 50), 2, border_radius=8)
        
        # Check if we are entering API Key dynamically
        if self.entering_api_key:
            # Mask key: show only last 4 chars, stars for others
            masked_key = "*" * (len(self.user_message) - 4) + self.user_message[-4:] if len(self.user_message) > 4 else "*" * len(self.user_message)
            prompt_text = "Enter Gemini API Key: " + masked_key + "_"
            input_color = COLOR_ACCENT
        elif self.is_typing:
            prompt_text = "You (Type): " + self.user_message + "_"
            input_color = COLOR_TEXT
        else:
            prompt_text = "Press TAB to type Chinese. Press SPACE to talk. Click dashboard panels to toggle settings."
            input_color = COLOR_BORDER
            
        lbl_input = self.font_sys.render(prompt_text, True, input_color)
        self.screen.blit(lbl_input, (40, self.height - 62))
        
        self.draw_microphone_icon(self.screen, self.mic_rect, self.is_listening)

    def render(self, face_detected):
        self.screen.fill(COLOR_BG)
        self.draw_grid()
        
        left_eye_surf = self.left_eye.draw(self.emotion, self.is_listening)
        right_eye_surf = self.right_eye.draw(self.emotion, self.is_listening)
        
        cy = self.height // 2 - 40
        eye_spacing = int(self.width * 0.18)
        
        lx = self.width // 2 - eye_spacing - left_eye_surf.get_width() // 2
        rx = self.width // 2 + eye_spacing - right_eye_surf.get_width() // 2
        
        self.screen.blit(left_eye_surf, (lx, cy - left_eye_surf.get_height() // 2))
        self.screen.blit(right_eye_surf, (rx, cy - right_eye_surf.get_height() // 2))
        
        self.draw_dashboard(face_detected)
        pygame.display.flip()

    def handle_typing_event(self, event):
        if not self.is_typing:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_TAB:
                self.is_typing = True
                self.user_message = ""
                pygame.key.start_text_input()
                input_rect = pygame.Rect(40, self.height - 75, self.width - 120, 50)
                pygame.key.set_text_input_rect(input_rect)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                mouse_pos = event.pos
                input_w = self.width - 40 - 60
                
                if mouse_pos[1] > 40:
                    if 20 <= mouse_pos[0] <= 20 + input_w and self.height - 75 <= mouse_pos[1] <= self.height - 25:
                        self.is_typing = True
                        self.user_message = ""
                        pygame.key.start_text_input()
                        input_rect = pygame.Rect(40, self.height - 75, self.width - 120, 50)
                        pygame.key.set_text_input_rect(input_rect)
            return None

        if event.type == pygame.TEXTINPUT:
            self.user_message += event.text
            return None

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.is_typing = False
                self.user_message = ""
                pygame.key.stop_text_input()
                if self.entering_api_key:
                    self.entering_api_key = False
            elif event.key == pygame.K_BACKSPACE:
                self.user_message = self.user_message[:-1]
            elif event.key == pygame.K_v and pygame.key.get_mods() & pygame.KMOD_CTRL:
                try:
                    clip = pygame.scrap.get_text()
                    if clip:
                        self.user_message += clip
                except Exception:
                    pass
            elif event.key in [pygame.K_RETURN, pygame.K_KP_ENTER]:
                msg = self.user_message.strip()
                self.is_typing = False
                self.user_message = ""
                pygame.key.stop_text_input()
                return msg if msg else None
            elif event.key == pygame.K_TAB:
                self.is_typing = False
                pygame.key.stop_text_input()
                if self.entering_api_key:
                    self.entering_api_key = False
        return None
