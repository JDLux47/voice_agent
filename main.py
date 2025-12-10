import asyncio
import vosk
import sounddevice as sd
import queue
import json
import pyttsx3
from agent import llm_agent

MODEL_PATH = "vosk-model-small-ru-0.22"
samplerate = 16000

# Очередь для аудио
q = queue.Queue()

def speech_playback(text):
    # Синтезатор речи
    engine = pyttsx3.init()

    for voice in engine.getProperty('voices'):
        if 'ru' in voice.id or 'russian' in voice.name.lower():
            engine.setProperty('voice', voice.id)
            break
    engine.say(text)
    engine.runAndWait()
    engine.stop()

def callback(indata, frames, time, status):
    q.put(bytes(indata))

def recognize_voice():
    print("Слушаю")
    with sd.RawInputStream(samplerate=samplerate, blocksize=8000, dtype='int16', channels=1, callback=callback):
        while True:
            data = q.get()
            if recognizer.AcceptWaveform(data):
                result = recognizer.Result()
                text = json.loads(result)["text"]
                print("Распознано:", text)
                return text

async def main():
    await llm_agent.init()
    while True:
        user_query = recognize_voice()
        if user_query != "":
            llm_answer = await llm_agent.get_agent_response(user_query)
            speech_playback(llm_answer)

if __name__ == "__main__":
    print("Загрузка модели распознавания речи Vosk...")
    model = vosk.Model(MODEL_PATH)
    recognizer = vosk.KaldiRecognizer(model, samplerate)
    asyncio.run(main())
