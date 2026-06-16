import os
import cv2
import json
import threading
import queue
import logging
import io
import subprocess
from PIL import Image

import pygame
from vision_processing import FaceTracker
from eyes_engine import RobotEyes
from voice_recorder import VoiceRecorder

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Global Settings
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL_NAME = "gemini-2.5-flash"

def speak_response_text(text, gender="Female"):
    """
    Synthesizes speech using Windows native SAPI (System.Speech) in a background thread.
    Selects voice dynamically based on the requested gender.
    """
    def run_sapi():
        escaped_text = text.replace("'", "''").replace('"', "").replace("\n", " ").replace("\r", " ")
        if not escaped_text.strip():
            return
        
        cmd = (
            f'PowerShell -Command "Add-Type -AssemblyName System.Speech; '
            f'$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; '
            f'$v = $s.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Gender -eq \'{gender}\' }} | Select-Object -First 1; '
            f'if ($v) {{ $s.SelectVoice($v.VoiceInfo.Name) }}; '
            f'$s.Speak(\'{escaped_text}\')"'
        )
        try:
            subprocess.run(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logging.error(f"Speech synthesis subprocess failed: {e}")
            
    threading.Thread(target=run_sapi, daemon=True).start()


class GeminiBrain:
    def __init__(self, api_key=None):
        self.client_genai = None
        self.client_generativeai = None
        self.mode = "mock"
        self.api_key = None
        
        # Load environment key or dynamic key
        if api_key:
            self.set_api_key(api_key)
        elif GEMINI_API_KEY:
            self.set_api_key(GEMINI_API_KEY)
            
    def set_api_key(self, api_key):
        """Dynamically (re)initializes the Gemini API client at runtime."""
        if not api_key:
            self.mode = "mock"
            self.api_key = None
            return False
            
        self.api_key = api_key
        
        # Try new SDK first
        try:
            from google import genai
            self.client_genai = genai.Client(api_key=self.api_key)
            self.mode = "genai"
            logging.info("Dynamically initialized new google-genai SDK.")
            return True
        except ImportError:
            # Fallback to legacy SDK
            try:
                import google.generativeai as genai_old
                genai_old.configure(api_key=self.api_key)
                self.client_generativeai = genai_old
                self.mode = "generativeai"
                logging.info("Dynamically initialized google-generativeai SDK fallback.")
                return True
            except ImportError:
                logging.warning("Failed to load Gemini SDK. Reverting to Mock mode.")
                self.mode = "mock"
                return False

    def query(self, prompt=None, image_bytes=None, audio_bytes=None):
        system_instruction = (
            "You are a friendly, expressive virtual companion robot brain. "
            "Analyze the inputs provided: the text message, the webcam image of the user, "
            "and/or the audio voice recording of the user. Respond conversationally and warmly. "
            "You MUST reply strictly with a JSON object containing exactly the keys: 'emotion' and 'response'. "
            "Choose 'emotion' from: 'happy', 'sad', 'thinking', 'neutral'. "
            "Example format: {\"emotion\": \"happy\", \"response\": \"Hello! I see you and hear you clearly!\"}. "
            "Do NOT wrap the output in markdown block like ```json ... ```, output raw JSON string only."
        )

        if self.mode == "mock":
            return self._mock_response(prompt, audio_bytes)

        try:
            if self.mode == "genai":
                from google.genai import types
                contents = []
                
                if image_bytes:
                    contents.append(
                        types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")
                    )
                if audio_bytes:
                    contents.append(
                        types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
                    )
                
                if prompt:
                    contents.append(prompt)
                elif audio_bytes:
                    contents.append("The user sent a voice recording. Please listen to their voice message and reply.")
                else:
                    contents.append("Hello robot companion!")

                response = self.client_genai.models.generate_content(
                    model=MODEL_NAME,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json"
                    )
                )
                text_response = response.text
                
            else: # "generativeai" fallback
                contents = []
                if image_bytes:
                    contents.append({
                        "mime_type": "image/jpeg",
                        "data": image_bytes
                    })
                if audio_bytes:
                    contents.append({
                        "mime_type": "audio/wav",
                        "data": audio_bytes
                    })
                
                if prompt:
                    contents.append(prompt)
                elif audio_bytes:
                    contents.append("The user sent a voice recording. Please listen to their voice message and reply.")
                else:
                    contents.append("Hello robot companion!")
                
                model = self.client_generativeai.GenerativeModel(
                    model_name='gemini-1.5-flash',
                    system_instruction=system_instruction
                )
                response = model.generate_content(
                    contents,
                    generation_config={"response_mime_type": "application/json"}
                )
                text_response = response.text

            logging.info(f"Gemini Multi-Modal Response: {text_response}")
            data = json.loads(text_response.strip())
            return {
                "emotion": data.get("emotion", "neutral"),
                "response": data.get("response", "我收到了，但我好像無法順利解讀。")
            }

        except Exception as e:
            logging.error(f"Gemini API request failed: {e}. Falling back to local simulation.")
            return self._mock_response(prompt, audio_bytes)

    def _mock_response(self, prompt, audio_bytes=None):
        if audio_bytes:
            return {
                "emotion": "happy",
                "response": "我聽到了你的語音對話！因為目前處於離線模擬模式（未設定 API Key），我無法真正解析你的錄音，但我的眼睛有在看著你喔！"
            }
            
        prompt_lower = prompt.lower() if prompt else ""
        if "開心" in prompt_lower or "快樂" in prompt_lower or "happy" in prompt_lower:
            return {"emotion": "happy", "response": "看到你這麼開心，我也覺得充滿了能量！很高興你今天心情好。"}
        elif "難過" in prompt_lower or "傷心" in prompt_lower or "哭" in prompt_lower or "sad" in prompt_lower:
            return {"emotion": "sad", "response": "別難過了，我就在這裡陪著你。抱抱！要不要深呼吸一下呢？"}
        elif "想" in prompt_lower or "思考" in prompt_lower or "why" in prompt_lower or "think" in prompt_lower:
            return {"emotion": "thinking", "response": "這真是一個有趣的問題，讓我想看...嗯，這很有深度呢！"}
        else:
            choices = [
                {"emotion": "neutral", "response": f"你跟我說了：「{prompt}」對吧？這真有趣！你今天過得好嗎？"},
                {"emotion": "happy", "response": "哇！真是太棒了！我也很享受跟你聊天的時光。"},
                {"emotion": "neutral", "response": "我在聽喔！我的相機跟追蹤晶片工作得很好，你看，我的瞳孔正跟著你走呢！"}
            ]
            import random
            return random.choice(choices)


class RobotApplication:
    def __init__(self):
        # 1. Initialize Pygame & Eyes Engine
        self.eyes = RobotEyes(width=1024, height=600)
        
        # 2. Initialize Camera
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            logging.warning("No webcam detected. Starting in Demo Mode (Cursor Tracking).")
            self.cap = None
        else:
            logging.info("Webcam successfully initialized.")
            
        # 3. Initialize MediaPipe Face Tracker
        self.tracker = FaceTracker(ema_alpha=0.15)
        
        # 4. Initialize Gemini Brain (starts dynamically)
        self.brain = GeminiBrain()
        
        # 5. Initialize Sound Recorder
        self.recorder = VoiceRecorder()
        
        # 6. Communication queue for background API threads
        self.response_queue = queue.Queue()
        self.api_thread = None
        
        # 7. Webcam window visibility status
        self.show_camera_view = True
        
        # 8. Voice selection (defaults to Female)
        self.voice_gender = "Female"
        
        # 9. State tracking for dynamic API key input
        self.entering_api_key = False
        
        self.sync_settings_to_gui()

    def sync_settings_to_gui(self):
        """Passes variables from the application state to the Pygame eyes engine display properties."""
        self.eyes.ai_online = (self.brain.mode != "mock")
        self.eyes.webcam_active = (self.cap is not None)
        self.eyes.voice_gender = self.voice_gender
        self.eyes.mirror_tracking = self.tracker.mirror_tracking
        self.eyes.show_camera_view = self.show_camera_view
        self.eyes.entering_api_key = self.entering_api_key

    def capture_frame_bytes(self):
        """Captures a frame from webcam and encodes it to JPEG bytes."""
        if self.cap is None:
            return None
        ret, frame = self.cap.read()
        if not ret:
            return None
        ret_enc, buffer = cv2.imencode('.jpg', frame)
        if not ret_enc:
            return None
        return buffer.tobytes()

    def call_gemini_worker(self, prompt, image_bytes, audio_bytes=None):
        """Runs inside a background thread to call the Gemini API."""
        response_data = self.brain.query(prompt, image_bytes, audio_bytes)
        self.response_queue.put(response_data)

    def toggle_voice_recording(self):
        """Starts/stops voice recording based on current state."""
        if not self.recorder.is_recording:
            try:
                self.eyes.set_listening(True)
                self.eyes.robot_response = "正在聆聽您的聲音... (再次按空白鍵或麥克風以停止)"
                self.recorder.start()
            except Exception as e:
                self.eyes.set_listening(False)
                self.eyes.robot_response = f"麥克風啟動失敗: {e}"
        else:
            self.eyes.set_listening(False)
            self.eyes.set_thinking(True)
            self.eyes.robot_response = "正在分析語音..."
            
            audio_bytes = self.recorder.stop()
            if audio_bytes:
                image_bytes = self.capture_frame_bytes()
                
                self.api_thread = threading.Thread(
                    target=self.call_gemini_worker,
                    args=(None, image_bytes, audio_bytes),
                    daemon=True
                )
                self.api_thread.start()
            else:
                self.eyes.set_thinking(False)
                self.eyes.robot_response = "未錄製到有效聲音。"

    def toggle_voice_gender(self):
        """Toggles SAPI voice gender and speaks confirmation."""
        if self.voice_gender == "Female":
            self.voice_gender = "Male"
            speak_response_text("已切換為男聲", "Male")
        else:
            self.voice_gender = "Female"
            speak_response_text("已切換為女聲", "Female")
        logging.info(f"Voice gender toggled: {self.voice_gender}")
        self.sync_settings_to_gui()

    def toggle_camera_view(self):
        """Toggles OpenCV preview window show/hide."""
        self.show_camera_view = not self.show_camera_view
        logging.info(f"Webcam preview toggled: {self.show_camera_view}")
        if not self.show_camera_view:
            try:
                cv2.destroyWindow("Companion Robot Webcam View")
            except:
                pass
        self.sync_settings_to_gui()

    def toggle_tracking_mirror(self):
        """Toggles horizontal eye gaze tracking coordinate direction."""
        self.tracker.mirror_tracking = not self.tracker.mirror_tracking
        logging.info(f"Webcam tracking mirroring toggled: {self.tracker.mirror_tracking}")
        self.sync_settings_to_gui()

    def start_api_key_input_mode(self):
        """Activates typing configuration for entering Gemini API Key dynamically."""
        self.entering_api_key = True
        self.eyes.entering_api_key = True
        self.eyes.is_typing = True
        self.eyes.user_message = ""
        self.eyes.robot_response = "請在下方輸入或貼上您的 Gemini API Key，然後按下 Enter 鍵啟用大腦。"
        pygame.key.start_text_input()
        input_rect = pygame.Rect(40, self.eyes.height - 75, self.eyes.width - 120, 50)
        pygame.key.set_text_input_rect(input_rect)
        logging.info("Dynamic API Key Input Mode activated.")
        self.sync_settings_to_gui()

    def run(self):
        running = True
        logging.info("Robot Main Loop Started. Click dashboard panels to toggle settings, Press TAB to type, SPACE to talk.")

        while running:
            # Sync key-entering cancel states dynamically if changed in Pygame engine
            if not self.eyes.entering_api_key and self.entering_api_key:
                self.entering_api_key = False
                self.sync_settings_to_gui()

            self.sync_settings_to_gui()

            # 1. Process Pygame Events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                
                # Window Resize
                elif event.type == pygame.VIDEORESIZE:
                    self.eyes.handle_resize(event.w, event.h)
                    logging.info(f"Window resized to {event.w}x{event.h}")
                
                # Check hotkeys when not in typing mode
                elif event.type == pygame.KEYDOWN and not self.eyes.is_typing:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE:
                        self.toggle_voice_recording()
                    elif event.key == pygame.K_c:
                        self.toggle_camera_view()
                    elif event.key == pygame.K_m:
                        self.toggle_tracking_mirror()
                    elif event.key == pygame.K_v:
                        self.toggle_voice_gender()
                
                # Mouse click checking
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if self.eyes.mic_rect.collidepoint(event.pos):
                        self.toggle_voice_recording()
                    elif not self.eyes.is_typing and event.pos[1] <= 40:
                        if self.eyes.panel_ai.collidepoint(event.pos):
                            # Clicked AI Connection Panel -> start entering key!
                            self.start_api_key_input_mode()
                        elif self.eyes.panel_cam.collidepoint(event.pos):
                            self.toggle_camera_view()
                        elif self.eyes.panel_voice.collidepoint(event.pos):
                            self.toggle_voice_gender()
                        elif self.eyes.panel_mirror.collidepoint(event.pos):
                            self.toggle_tracking_mirror()
                        
                # Handle typing (Chinese IME supported)
                user_msg = self.eyes.handle_typing_event(event)
                if user_msg:
                    if self.entering_api_key:
                        # Process dynamically entered API key
                        self.entering_api_key = False
                        self.eyes.entering_api_key = False
                        
                        success = self.brain.set_api_key(user_msg)
                        if success and self.brain.mode != "mock":
                            self.eyes.robot_response = "金鑰設定成功！已啟用 Gemini 多模態大腦。"
                            speak_response_text("金鑰設定成功，已啟用大腦連線。", self.voice_gender)
                        else:
                            self.eyes.robot_response = "金鑰無效或初始化失敗，維持本地模擬對話。"
                            speak_response_text("金鑰設定失敗。", self.voice_gender)
                        
                        self.sync_settings_to_gui()
                    else:
                        # Process standard chat message query
                        logging.info(f"User sent text: {user_msg}")
                        self.eyes.set_thinking(True)
                        self.eyes.robot_response = "讓我想想看..."
                        
                        image_bytes = self.capture_frame_bytes()
                        
                        self.api_thread = threading.Thread(
                            target=self.call_gemini_worker,
                            args=(user_msg, image_bytes, None),
                            daemon=True
                        )
                        self.api_thread.start()

            # 2. Process background thread responses (if any)
            try:
                response_data = self.response_queue.get_nowait()
                emotion = response_data.get("emotion", "neutral")
                response = response_data.get("response", "")
                
                self.eyes.set_thinking(False)
                self.eyes.set_emotion(emotion)
                self.eyes.robot_response = response
                
                logging.info(f"Updated emotion: {emotion}, response: {response}")
                speak_response_text(response, self.voice_gender)
                
            except queue.Empty:
                pass

            # 3. Read camera frame & track face center
            face_detected = False
            offset_x, offset_y = None, None
            
            if self.cap is not None:
                ret, frame = self.cap.read()
                if ret:
                    res = self.tracker.process_frame(frame)
                    offset_x, offset_y, debug_frame = res
                    if offset_x is not None and offset_y is not None:
                        face_detected = True
                        
                    # Show/Hide separate webcam view window dynamically
                    if self.show_camera_view:
                        cv2.imshow("Companion Robot Webcam View", debug_frame)
                        cv2.waitKey(1)
                    else:
                        try:
                            if cv2.getWindowProperty("Companion Robot Webcam View", cv2.WND_PROP_VISIBLE) >= 0:
                                cv2.destroyWindow("Companion Robot Webcam View")
                        except:
                            pass
                        
            # Fallback to mouse tracking
            if not face_detected:
                mouse_x, mouse_y = pygame.mouse.get_pos()
                raw_mx = (mouse_x - self.eyes.width / 2) / (self.eyes.width / 2)
                raw_my = (mouse_y - self.eyes.height / 2) / (self.eyes.height / 2)
                
                if hasattr(self, 'mouse_x_smooth'):
                    self.mouse_x_smooth += 0.1 * (raw_mx - self.mouse_x_smooth)
                    self.mouse_y_smooth += 0.1 * (raw_my - self.mouse_y_smooth)
                else:
                    self.mouse_x_smooth = 0.0
                    self.mouse_y_smooth = 0.0
                
                offset_x = self.mouse_x_smooth
                offset_y = self.mouse_y_smooth

            # 4. Update and Render Pygame Screen
            self.eyes.update(offset_x, offset_y)
            self.eyes.render(face_detected=face_detected)

        # Cleanup
        if self.cap is not None:
            self.cap.release()
        self.tracker.close()
        cv2.destroyAllWindows()
        pygame.quit()
        logging.info("Robot Core successfully shut down.")

if __name__ == "__main__":
    app = RobotApplication()
    app.run()
