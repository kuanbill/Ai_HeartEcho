import numpy as np
import sounddevice as sd
import wave
import io
import logging


class VoiceRecorder:
    def __init__(self, sample_rate=16000):
        self.sample_rate = sample_rate
        self.is_recording = False
        self.frames = []
        self.stream = None

    def _audio_callback(self, indata, frames, time, status):
        if self.is_recording:
            self.frames.append(indata.copy())

    def start(self):
        if self.is_recording:
            return
        self.frames = []
        try:
            self.stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="int16",
                callback=self._audio_callback,
            )
            self.stream.start()
            self.is_recording = True
            logging.info("Voice recording started.")
        except Exception as e:
            self.is_recording = False
            self.stream = None
            logging.error(f"Failed to start recording: {e}")
            raise

    def stop(self):
        if not self.is_recording:
            return None
        self.is_recording = False
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        logging.info("Voice recording stopped.")

        if not self.frames:
            return None

        try:
            audio_data = np.concatenate(self.frames, axis=0)
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(self.sample_rate)
                wf.writeframes(audio_data.tobytes())
            return buffer.getvalue()
        except Exception as e:
            logging.error(f"Failed to encode audio: {e}")
            return None
