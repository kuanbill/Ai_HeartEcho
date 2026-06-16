import cv2
import numpy as np
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

try:
    import mediapipe as mp
    # Check if Solutions API is actually available in the namespace (in some packages it is removed/missing)
    MEDIAPIPE_AVAILABLE = hasattr(mp, 'solutions')
    if not MEDIAPIPE_AVAILABLE:
        logging.warning("MediaPipe package is installed but does not contain the 'solutions' module (newer Tasks-only versions). Face tracking will be unavailable (falling back to mouse control).")
except ImportError:
    MEDIAPIPE_AVAILABLE = False
    logging.warning("MediaPipe is not installed. Face tracking will be unavailable (falling back to mouse control).")

class FaceTracker:
    def __init__(self, ema_alpha=0.15):
        """
        Initializes the MediaPipe face mesh tracker.
        
        Args:
            ema_alpha (float): Smoothing factor for exponential moving average.
                               Value between 0 (no movement) and 1 (instant movement).
        """
        self.ema_alpha = ema_alpha
        self.smooth_x = 0.0
        self.smooth_y = 0.0
        self.face_detected = False
        self.mirror_tracking = False  # Allows user to flip horizontal tracking direction
        
        if MEDIAPIPE_AVAILABLE:
            self.mp_face_mesh = mp.solutions.face_mesh
            self.face_mesh = self.mp_face_mesh.FaceMesh(
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
        else:
            self.face_mesh = None

    def process_frame(self, frame):
        """
        Processes a BGR OpenCV frame, draws overlays on a copy of the frame,
        and returns the normalized face position offset and the debug frame.
        
        Returns:
            tuple: (offset_x, offset_y, debug_frame)
                   - offset_x, offset_y range from -1.0 to 1.0 (or None if no face is detected).
                   - debug_frame is a copy of the camera frame with landmarks and status text drawn on it.
        """
        debug_frame = frame.copy()
        
        if not MEDIAPIPE_AVAILABLE or self.face_mesh is None:
            self.face_detected = False
            cv2.putText(debug_frame, "MediaPipe solutions offline - Mouse Mode", (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            return None, None, debug_frame

        # Convert the BGR image to RGB before processing.
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb_frame)

        if results.multi_face_landmarks:
            self.face_detected = True
            face_landmarks = results.multi_face_landmarks[0]
            
            h, w, c = frame.shape
            
            # Draw Face Mesh landmarks (green dots) for debugging visual feedback
            for idx, landmark in enumerate(face_landmarks.landmark):
                cx, cy = int(landmark.x * w), int(landmark.y * h)
                # Iris landmarks are 468-477 (if refine_landmarks=True)
                if idx >= 468:
                    cv2.circle(debug_frame, (cx, cy), 1, (255, 0, 128), -1)  # draw iris pink
                else:
                    cv2.circle(debug_frame, (cx, cy), 1, (0, 255, 0), -1)    # draw face mesh green
            
            # Compute face center (average of all landmarks)
            xs = [landmark.x for landmark in face_landmarks.landmark]
            ys = [landmark.y for landmark in face_landmarks.landmark]
            
            face_x = sum(xs) / len(xs)
            face_y = sum(ys) / len(ys)
            
            # Draw a big blue target crosshair at the detected face center
            ccx, ccy = int(face_x * w), int(face_y * h)
            cv2.circle(debug_frame, (ccx, ccy), 8, (255, 0, 0), 2)
            cv2.line(debug_frame, (ccx - 12, ccy), (ccx + 12, ccy), (255, 0, 0), 2)
            cv2.line(debug_frame, (ccx, ccy - 12), (ccx, ccy + 12), (255, 0, 0), 2)
            
            mirror_msg = "ON" if self.mirror_tracking else "OFF"
            cv2.putText(debug_frame, f"FACE TRACKED | MIRROR: {mirror_msg}", (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            
            # Calculate offset from center (0.5, 0.5) and normalize to [-1.0, 1.0]
            raw_offset_x = (face_x - 0.5) * 2.0
            raw_offset_y = (face_y - 0.5) * 2.0
            
            # Gaze direction correction:
            # If mirror_tracking is False (default for unmirrored standard feeds), we invert raw_offset_x
            # to make the robot eyes follow the user's head correctly.
            # If mirror_tracking is True, we don't invert it.
            if not self.mirror_tracking:
                raw_offset_x = -raw_offset_x
            
            # Apply Exponential Moving Average (EMA) for smooth tracking
            self.smooth_x = self.smooth_x + self.ema_alpha * (raw_offset_x - self.smooth_x)
            self.smooth_y = self.smooth_y + self.ema_alpha * (raw_offset_y - self.smooth_y)
            
            self.smooth_x = max(-1.0, min(1.0, self.smooth_x))
            self.smooth_y = max(-1.0, min(1.0, self.smooth_y))
            
            return self.smooth_x, self.smooth_y, debug_frame
        else:
            self.face_detected = False
            cv2.putText(debug_frame, "NO FACE DETECTED - Mouse Control", (15, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            return None, None, debug_frame

    def close(self):
        """Releases MediaPipe resources."""
        if self.face_mesh:
            self.face_mesh.close()
            logging.info("MediaPipe face tracker resources released.")
