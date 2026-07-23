import pvporcupine
import pyaudio
import numpy as np
import struct

class WakeWordDetector:
    def __init__(self, keyword="jarvis", sensitivity=0.5):
        # Используем встроенное ключевое слово (без файла!)
        self.porcupine = pvporcupine.create(
            keywords=[keyword],
            sensitivities=[sensitivity]
        )
        self.audio = pyaudio.PyAudio()
        self.stream = None
        self.frame_length = 512
        self.sample_rate = 16000
        self.is_listening = True

    def start_stream(self):
        self.stream = self.audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=self.sample_rate,
            input=True,
            frames_per_buffer=self.frame_length
        )
        self.stream.start_stream()

    def stop_stream(self):
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
        self.audio.terminate()

    def listen(self, on_wake_word=None):
        self.start_stream()
        print("[WakeWord] Слушаю... (Скажите 'Jarvis')")
        while self.is_listening:
            try:
                pcm = self.stream.read(self.frame_length, exception_on_overflow=False)
                pcm_array = np.frombuffer(pcm, dtype=np.int16)
                keyword_index = self.porcupine.process(pcm_array)
                if keyword_index >= 0:
                    print("[WakeWord] Пробуждение!")
                    if on_wake_word:
                        on_wake_word()
            except Exception as e:
                print(f"[WakeWord] Ошибка: {e}")
                break
        self.stop_stream()

    def shutdown(self):
        self.is_listening = False
        self.stop_stream()

if __name__ == "__main__":
    def on_wake():
        print(">>> ДЖАРВИС ПРОСНУЛСЯ <<<")
    detector = WakeWordDetector()
    try:
        detector.listen(on_wake_word=on_wake)
    except KeyboardInterrupt:
        print("\n[WakeWord] Остановлен.")