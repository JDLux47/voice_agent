import asyncio
import base64
import logging
import os
import sys
import aiohttp
from yandex_cloud_ml_sdk._experimental.audio.microphone import AsyncMicrophone
from yandex_cloud_ml_sdk._experimental.audio.out import AsyncAudioOut
from dotenv import load_dotenv

load_dotenv()

assert sys.version_info >= (3, 10), "Python 3.10+ is required"

YANDEX_CLOUD_FOLDER_ID = os.getenv("YANDEX_CLOUD_FOLDER_ID")
YANDEX_CLOUD_API_KEY = os.getenv("YANDEX_CLOUD_API_KEY")

VOICE = "dasha"
IN_RATE = 44100
OUT_RATE = 44100

WSS_URL = (
    f"wss://rest-assistant.api.cloud.yandex.net/v1/realtime/openai"
    f"?model=gpt://{YANDEX_CLOUD_FOLDER_ID}/speech-realtime-250923"
)
HEADERS = {"Authorization": f"api-key {YANDEX_CLOUD_API_KEY}"}

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

def b64_encode(b: bytes) -> str:
    return base64.b64encode(b).decode("ascii")

def b64_decode(s: str) -> bytes:
    return base64.b64decode(s)

async def setup_session(ws):
    await ws.send_json({
        "type": "session.update",
        "session": {
            "instructions": "Ты голосовой ассистент. Помоги кратко и по делу.",
            "modalities": ["text", "audio"],
            "input_audio_format": "pcm16",
            "output_audio_format": "pcm16",
            "turn_detection": {
                "type": "server_vad",
                "threshold": 0.5,
                "silence_duration_ms": 400,
            },
            "voice": VOICE,
            "tools": []
        }
    })

async def uplink(ws):
    mic = AsyncMicrophone(samplerate=IN_RATE)
    async for pcm in mic:
        try:
            await ws.send_json({
                "type": "input_audio_buffer.append",
                "audio": b64_encode(pcm)
            })
        except aiohttp.ClientConnectionResetError:
            logger.info("Websocket закрыт.")
            return

async def downlink(ws, audio_out):
    play_epoch = 0
    current_response_epoch = None
    async for msg in ws:
        if msg.type != aiohttp.WSMsgType.TEXT:
            continue
        message = msg.json() if hasattr(msg, "json") else json.loads(msg.data)
        msg_type = message.get("type")
        match msg_type:
            case "response.output_audio.delta":
                if current_response_epoch == play_epoch:
                    delta = message["delta"]
                    await audio_out.write(b64_decode(delta))
            case "input_audio_buffer.speech_started":
                play_epoch += 1
                current_response_epoch = None
                await audio_out.clear()
            case "response.created":
                current_response_epoch = play_epoch
            case "error":
                logger.error("Ошибка сервера: %s", message.get("error"))
            case _:
                pass
    logger.info("WS соединение закрыто.")

async def main():
    print("Говорите. Для выхода нажмите Ctrl+C.")
    try:
        async with aiohttp.ClientSession() as session:
            async with session.ws_connect(WSS_URL, headers=HEADERS, heartbeat=20.0) as ws:
                await setup_session(ws)
                async with AsyncAudioOut(samplerate=OUT_RATE) as audio_out:
                    await asyncio.gather(uplink(ws), downlink(ws, audio_out))
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass

if __name__ == "__main__":
    asyncio.run(main())
