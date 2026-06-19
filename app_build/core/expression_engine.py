import pygame
import math
import random


class CartoonFace:
    def __init__(self, size=200):
        self.size = size
        self.cx = size // 2
        self.cy = size // 2
        self.head_r = int(size * 0.42)

        self.gaze_x = 0.0
        self.gaze_y = 0.0
        self.emotion = "neutral"
        self.is_thinking = False
        self.is_listening = False

        self.blink_progress = 0.0
        self.is_blinking = False
        self.blink_timer = 0
        self.blink_duration = 180
        self.blink_cooldown = 0

        self.pulse_timer = 0.0
        self.thinking_timer = 0.0
        self.drift_angle = 0.0

        self.mouth_curve = 0.0
        self.target_mouth = 0.0
        self.eye_openness = 1.0
        self.target_eye_open = 1.0

    def update(self, dt, gaze_x, gaze_y, emotion, is_thinking, is_listening):
        self.gaze_x = gaze_x if gaze_x is not None else 0.0
        self.gaze_y = gaze_y if gaze_y is not None else 0.0
        self.emotion = emotion
        self.is_thinking = is_thinking
        self.is_listening = is_listening

        if is_listening:
            self.pulse_timer += 0.006 * dt
        else:
            self.pulse_timer = 0.0

        self.thinking_timer += dt * 0.001
        if is_thinking:
            self.drift_angle += 0.004 * dt
            self.gaze_x = 0.3 * math.cos(self.drift_angle)
            self.gaze_y = -0.3 + 0.1 * math.sin(self.drift_angle)

        self._compute_targets()
        lerp = 0.1
        self.mouth_curve += (self.target_mouth - self.mouth_curve) * lerp
        self.eye_openness += (self.target_eye_open - self.eye_openness) * lerp
        self._update_blink(dt)

    def _compute_targets(self):
        e = self.emotion
        if e == "happy":
            self.target_mouth = 1.0
            self.target_eye_open = 0.6
        elif e == "sad":
            self.target_mouth = -0.8
            self.target_eye_open = 0.5
        elif e == "thinking":
            self.target_mouth = -0.2
            self.target_eye_open = 0.9
        elif e == "angry":
            self.target_mouth = -1.0
            self.target_eye_open = 0.4
        elif e == "surprised":
            self.target_mouth = -0.5
            self.target_eye_open = 1.2
        else:
            self.target_mouth = 0.3
            self.target_eye_open = 1.0

    def _update_blink(self, dt):
        if self.is_blinking:
            self.blink_timer += dt
            half = self.blink_duration / 2.0
            if self.blink_timer < half:
                self.blink_progress = self.blink_timer / half
            elif self.blink_timer < self.blink_duration:
                self.blink_progress = 1.0 - (self.blink_timer - half) / half
            else:
                self.blink_progress = 0.0
                self.is_blinking = False
                self.blink_timer = 0
                self.blink_cooldown = random.randint(800, 3000)
        else:
            self.blink_cooldown -= dt
            if self.blink_cooldown <= 0:
                self.is_blinking = True
                self.blink_timer = 0

    def draw(self):
        s = self.size
        surf = pygame.Surface((s, s), pygame.SRCALPHA)
        cx, cy = self.cx, self.cy
        r = self.head_r

        scale = 1.0
        if self.is_listening:
            scale = 1.0 + 0.02 * math.sin(self.pulse_timer)
        r = int(r * scale)

        yellow_light = (255, 220, 50)
        yellow_mid = (245, 190, 20)
        yellow_dark = (200, 140, 0)
        yellow_shadow = (160, 100, 0)

        for i in range(r, 0, -1):
            t = i / r
            cr = int(yellow_light[0] * t + yellow_dark[0] * (1 - t))
            cg = int(yellow_light[1] * t + yellow_dark[1] * (1 - t))
            cb = int(yellow_light[2] * t + yellow_dark[2] * (1 - t))
            pygame.draw.circle(surf, (cr, cg, cb), (cx, cy), i)

        highlight_r = int(r * 0.35)
        highlight_surf = pygame.Surface((highlight_r * 2, highlight_r * 2), pygame.SRCALPHA)
        for i in range(highlight_r, 0, -1):
            alpha = int(120 * (i / highlight_r))
            pygame.draw.circle(highlight_surf, (255, 255, 255, alpha), (highlight_r, highlight_r), i)
        surf.blit(highlight_surf, (cx - int(r * 0.25) - highlight_r, cy - int(r * 0.35) - highlight_r))

        eye_sep = int(r * 0.38)
        eye_y = cy - int(r * 0.15)
        eye_rx = int(r * 0.22)
        eye_ry = int(r * 0.25 * min(self.eye_openness, 1.0))

        pupil_r = int(eye_rx * 0.5)
        gaze_clamp = 0.3
        px = int(self.gaze_x * gaze_clamp * eye_rx)
        py = int(self.gaze_y * gaze_clamp * eye_ry)

        blink_h = max(1, int(eye_ry * (1.0 - self.blink_progress)))

        for side in [-1, 1]:
            ex = cx + side * eye_sep
            ey = eye_y

            if self.blink_progress > 0.9:
                pygame.draw.line(surf, (50, 50, 50), (ex - eye_rx, ey), (ex + eye_rx, ey), 4)
            else:
                eye_rect = pygame.Rect(ex - eye_rx, ey - blink_h, eye_rx * 2, blink_h * 2)
                pygame.draw.ellipse(surf, (255, 255, 255), eye_rect)
                pygame.draw.ellipse(surf, (40, 40, 40), eye_rect, 2)

                iris_r = int(eye_rx * 0.65)
                ix = ex + px
                iy = ey + py
                ix = max(ex - eye_rx + iris_r, min(ex + eye_rx - iris_r, ix))
                iy = max(ey - blink_h + iris_r, min(ey + blink_h - iris_r, iy))

                pygame.draw.circle(surf, (30, 30, 30), (ix, iy), iris_r)
                pygame.draw.circle(surf, (10, 10, 10), (ix, iy), pupil_r)

                hl_r = max(2, int(pupil_r * 0.4))
                pygame.draw.circle(surf, (255, 255, 255), (ix - int(pupil_r * 0.3), iy - int(pupil_r * 0.3)), hl_r)

        mouth_y = cy + int(r * 0.3)
        mouth_w = int(r * 0.45)
        mouth_h = int(r * 0.2 * self.mouth_curve)

        if self.emotion == "surprised":
            mrx = int(r * 0.15)
            mry = int(r * 0.2)
            pygame.draw.ellipse(surf, (80, 30, 30), (cx - mrx, mouth_y - mry, mrx * 2, mry * 2))
            pygame.draw.ellipse(surf, (40, 20, 20), (cx - mrx, mouth_y - mry, mrx * 2, mry * 2), 2)
        elif self.emotion == "happy" and self.mouth_curve > 0.5:
            pts = [
                (cx - mouth_w, mouth_y - abs(mouth_h) // 3),
                (cx - mouth_w // 2, mouth_y + abs(mouth_h)),
                (cx, mouth_y + abs(mouth_h) + int(r * 0.05)),
                (cx + mouth_w // 2, mouth_y + abs(mouth_h)),
                (cx + mouth_w, mouth_y - abs(mouth_h) // 3),
            ]
            pygame.draw.lines(surf, (180, 50, 50), False, pts, 4)
            inner_pts = [
                (cx - mouth_w + 5, mouth_y - abs(mouth_h) // 3 + 5),
                (cx - mouth_w // 2 + 5, mouth_y + abs(mouth_h) - 3),
                (cx, mouth_y + abs(mouth_h) + int(r * 0.05) - 3),
                (cx + mouth_w // 2 - 5, mouth_y + abs(mouth_h) - 3),
                (cx + mouth_w - 5, mouth_y - abs(mouth_h) // 3 + 5),
            ]
            pygame.draw.lines(surf, (220, 80, 80), False, inner_pts, 2)
        elif self.mouth_curve < -0.3:
            pts = [
                (cx - mouth_w, mouth_y + abs(mouth_h)),
                (cx, mouth_y - abs(mouth_h) // 2),
                (cx + mouth_w, mouth_y + abs(mouth_h)),
            ]
            pygame.draw.lines(surf, (50, 50, 50), False, pts, 3)
        else:
            start_y = mouth_y
            end_y = mouth_y + abs(mouth_h) if mouth_h > 0 else mouth_y - abs(mouth_h) // 2
            pygame.draw.line(surf, (50, 50, 50), (cx - mouth_w, start_y), (cx + mouth_w, end_y), 3)

        if self.emotion == "happy":
            blush_r = int(r * 0.1)
            blush_a = 50
            for side in [-1, 1]:
                bx = cx + side * int(r * 0.55)
                by = cy + int(r * 0.15)
                blush_surf = pygame.Surface((blush_r * 2, blush_r * 2), pygame.SRCALPHA)
                pygame.draw.circle(blush_surf, (255, 150, 150, blush_a), (blush_r, blush_r), blush_r)
                surf.blit(blush_surf, (bx - blush_r, by - blush_r))

        if self.is_thinking:
            dot_y = cy + int(r * 0.6)
            for i in range(3):
                dx = cx - int(r * 0.2) + i * int(r * 0.15)
                dy_offset = int(3 * math.sin(self.thinking_timer * 3 + i * 0.8))
                dot_r = max(2, int(r * 0.03))
                pygame.draw.circle(surf, (100, 100, 100), (dx, dot_y + dy_offset), dot_r)

        return surf
