import sounddevice as sd
import numpy as np
import wave
import io
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

class VoiceRecorder:
    def __init__(self, sample_rate=16000):
        self.sample_rate = sample_rate
        self.is_recording = False
        self.frames = []
        self.stream = None

    def _audio_callback(self, indata, frames, time, status):
        """Callback triggered by sounddevice on a background thread when audio is captured."""
        if self.is_recording:
            # We copy the buffer data to keep it in our list
            self.frames.append(indata.copy())

    def start(self):
        """Starts asynchronous audio recording from default microphone input."""
        if self.is_recording:
            return
        
        self.is_recording = True
        self.frames = []
        
        try:
            self.stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype='int16',
                callback=self._audio_callback
            )
            self.stream.start()
            logging.info("Audio recording stream started successfully.")
        except Exception as e:
            self.is_recording = False
            self.stream = None
            logging.error(f"Failed to start audio recording stream: {e}")
            raise e

    def stop(self):
        """
        Stops recording and returns the raw WAV file bytes.
        Returns None if not currently recording or no data captured.
        """
        if not self.is_recording:
            return None
            
        self.is_recording = False
        
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception as e:
                logging.error(f"Error while closing audio recording stream: {e}")
            self.stream = None

        if not self.frames:
            logging.warning("No audio frames were captured.")
            return None

        # Concatenate all numpy array blocks
        audio_data = np.concatenate(self.frames, axis=0)
        
        # Write to in-memory WAV file
        wav_io = io.BytesIO()
        try:
            with wave.open(wav_io, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2) # 16-bit (2 bytes per sample)
                wf.setframerate(self.sample_rate)
                wf.writeframes(audio_data.tobytes())
            logging.info("Audio recording stopped and converted to WAV bytes successfully.")
            return wav_io.getvalue()
        except Exception as e:
            logging.error(f"Failed to generate WAV file: {e}")
            return None
