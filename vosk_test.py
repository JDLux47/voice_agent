import os
import queue
import json
import sounddevice as sd
from vosk import Model, KaldiRecognizer
import torch
import threading
from gigachat import GigaChat
from dotenv import load_dotenv

load_dotenv()

# ==== ПАРАМЕТРЫ ====
VOSK_MODEL_PATH = "vosk-model-small-ru-0.22"
TTS_SAMPLE_RATE = 48000
TTS_SPEAKER = 'baya'
GIGACHAT_TOKEN = os.getenv("GIGACHAT_TOKEN")

print("Загрузка модели распознавания речи Vosk...")
vosk_model = Model(VOSK_MODEL_PATH)
rec = KaldiRecognizer(vosk_model, 16000)

print("Загрузка Silero TTS...")
tts_model, example_texts = torch.hub.load(
    repo_or_dir='snakers4/silero-models',
    model='silero_tts',
    language='ru',
    speaker='v3_1_ru'
)
print("Модели загружены.\n")

q = queue.Queue()

def callback(indata, frames, time_, status):
    q.put(bytes(indata))

class Speaker:
    def __init__(self):
        self._play_thread = None
        self._stop_flag = threading.Event()
        self._lock = threading.Lock()

    def say(self, audio, sample_rate):
        self.stop()
        def play_audio():
            sd.play(audio, sample_rate)
            sd.wait()
        self._stop_flag.clear()
        self._play_thread = threading.Thread(target=play_audio, daemon=True)
        self._play_thread.start()

    def stop(self):
        with self._lock:
            try:
                sd.stop()
            except Exception:
                pass

speaker = Speaker()

def get_gigachat_response(user_text):
    with GigaChat(credentials=GIGACHAT_TOKEN, verify_ssl_certs=False) as giga:
        response = giga.chat(user_text)
        return response.choices[0].message.content

def recognize_and_reply():
    print("Говорите!\n")
    with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16', channels=1, callback=callback):
        while True:
            data = q.get()
            if rec.AcceptWaveform(data):
                res = json.loads(rec.Result())
                text = res.get("text", "").strip()
                if text:
                    # Перебиваем только по факту НОВОЙ реплики:
                    speaker.stop()
                    print("Вы сказали:", text)
                    try:
                        reply = get_gigachat_response(text + " Ответ должен быть не более 500 символов. Английские слова пиши на русском языке. Числа пиши не цифрами, а текстом")
                    except Exception as e:
                        reply = "Произошла ошибка GigaChat: " + str(e)
                    print("ИИ-ответ:", reply)
                    audio = tts_model.apply_tts(
                        text=reply,
                        speaker=TTS_SPEAKER,
                        sample_rate=TTS_SAMPLE_RATE
                    )
                    speaker.say(audio, TTS_SAMPLE_RATE)

if __name__ == '__main__':
    try:
        recognize_and_reply()
    except KeyboardInterrupt:
        print('\nЗавершено пользователем.')
