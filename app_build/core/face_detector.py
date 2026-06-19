import cv2
import json
import os
import math
import time
import logging
import numpy as np

logger = logging.getLogger(__name__)


class FaceRecognizer:
    def __init__(self, storage_path=None):
        if storage_path is None:
            storage_path = os.path.join(os.path.dirname(__file__), "face_database.json")
        self.storage_path = storage_path
        self.users = []
        self.face_cascade = None
        self._load()

        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.face_cascade = cv2.CascadeClassifier(cascade_path)
        if self.face_cascade.empty():
            logger.warning("Failed to load Haar cascade. Face recognition disabled.")
            self.face_cascade = None

    def _load(self):
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.users = data.get("users", [])
            except Exception:
                self.users = []
        else:
            self.users = []

    def save(self):
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump({"users": self.users}, f, ensure_ascii=False, indent=2)

    def _encode_face(self, frame, face_rect):
        x, y, w, h = face_rect
        face_img = frame[y:y + h, x:x + w]
        if face_img.size == 0:
            return None
        gray = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY)
        resized = cv2.resize(gray, (100, 100))
        normalized = resized.astype(np.float32) / 255.0
        return normalized.flatten().tolist()

    def detect_faces(self, frame):
        if self.face_cascade is None:
            return []
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
        )
        return faces if len(faces) > 0 else []

    def detect_and_encode(self, frame):
        faces = self.detect_faces(frame)
        if len(faces) == 0:
            return None, None, None
        face_rect = faces[0]
        encoding = self._encode_face(frame, face_rect)
        return face_rect, encoding, frame

    def _distance(self, enc1, enc2):
        e1 = np.array(enc1)
        e2 = np.array(enc2)
        return float(np.linalg.norm(e1 - e2))

    def recognize(self, encoding, threshold=25.0):
        if not self.users or encoding is None:
            return "unknown", None

        best_name = "unknown"
        best_dist = float("inf")

        for user in self.users:
            for sample_enc in user.get("encodings", []):
                dist = self._distance(encoding, sample_enc)
                if dist < best_dist:
                    best_dist = dist
                    best_name = user["name"]

        if best_dist < threshold:
            confidence = max(0, 1.0 - best_dist / threshold)
            return best_name, confidence
        return "unknown", None

    def register_user(self, name, encoding):
        for user in self.users:
            if user["name"] == name:
                encs = user.get("encodings", [])
                if len(encs) < 5:
                    encs.append(encoding)
                    user["encodings"] = encs
                    user["sample_count"] = len(encs)
                    self.save()
                    logger.info(f"Added sample for {name} (total: {len(encs)})")
                return True

        self.users.append({
            "name": name,
            "encodings": [encoding],
            "registered": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "sample_count": 1,
        })
        self.save()
        logger.info(f"Registered new user: {name}")
        return True

    def delete_user(self, name):
        before = len(self.users)
        self.users = [u for u in self.users if u["name"] != name]
        if len(self.users) < before:
            self.save()
            return True
        return False

    def get_known_users(self):
        return [{"name": u["name"], "samples": u.get("sample_count", 1)} for u in self.users]

    def draw_debug(self, frame, face_rect, name=None, confidence=None):
        if face_rect is None:
            return frame
        x, y, w, h = face_rect
        color = (0, 220, 120) if name and name != "unknown" else (0, 160, 255)
        cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        label = name if name else "face"
        if confidence is not None:
            label += f" {confidence:.0%}"
        cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        return frame
