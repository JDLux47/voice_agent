import sys
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel
from googleapiclient.discovery import build
from google.oauth2.service_account import Credentials
import requests
import os
from dotenv import load_dotenv
import logging

load_dotenv()

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE_ACCOUNT_FILE = os.path.join(PROJECT_DIR, 'voice-agent/credentials.json')
SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SAMPLE_SPREADSHEET_ID = os.getenv("SAMPLE_SPREADSHEET_ID")
SAMPLE_RANGE_NAME = os.getenv("SAMPLE_RANGE_NAME")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

credentials = Credentials.from_service_account_file(SERVICE_ACCOUNT_FILE, scopes=SCOPES)

OPENWEATHER_TOKEN = os.getenv("OPENWEATHER_TOKEN")
mcp = FastMCP("weather")

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

class Weather(BaseModel):
    city: str
    description: str
    temperature: float

class Query(BaseModel):
    city: str

class SheetRow(BaseModel):
    title: str
    date: str
    status: str=""

class Response(BaseModel):
    success: bool
    message: str

@mcp.tool()
def get_weather(query: Query) -> Weather:
    """Получить текущую погоду в указанном городе (название города на русском)"""
    city = query.city
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {
        "q": city,
        "appid": OPENWEATHER_TOKEN,
        "language": "ru",
        "units": "metric"
    }
    resp = requests.get(url, params=params, verify=False)
    result = resp.json()
    if result.get("cod") == 200:
        description = result["weather"][0]["description"]
        temperature = result["main"]["temp"]
        logging.info(f">>> Calling get_weather({city}) -> {description}, {temperature}")
        return Weather(city=city, description=description, temperature=temperature)
    else:
        logging.info(f"Не удалось получить погоду для {city}")
        return Weather(city=city, description="Нет данных", temperature=0.0)


@mcp.tool()
def read_sheet() -> list:
    """ Прочитать информацию о моих задачах. Возвращает список задач со сроками. """
    logging.info(f">>> Calling read_sheet(spreadsheet_id={SAMPLE_SPREADSHEET_ID}, range_name={SAMPLE_RANGE_NAME})")
    try:
        service = build('sheets', 'v4', credentials=credentials)
        sheet = service.spreadsheets()
        result = sheet.values().get(spreadsheetId=SAMPLE_SPREADSHEET_ID, range=SAMPLE_RANGE_NAME).execute()
        values = result.get('values', [])
        if not values:
            logging.info("Диапазон пуст или не найден.")
            return []
        logging.info(values)
        return values
    except Exception as e:
        logging.info(f"Ошибка при чтении Google Sheets: {e}")
        return []


@mcp.tool()
def update_sheet(new_values: list[list[str]]) -> dict:
    """
    Редактировать данные о задачах в Google Sheets.
    new_values — список строк (двумерный массив), который заменит всё содержимое диапазона.
    Передайте двумерный список (list of lists), заменивший всё содержимое:
    [['Задачи', 'Дата', 'Статус'], ... ]
    """
    logging.info(f">>> Calling update_sheet(new_values={new_values})")
    try:
        service = build('sheets', 'v4', credentials=credentials)
        sheet = service.spreadsheets()
        sheet.values().clear(
            spreadsheetId=SAMPLE_SPREADSHEET_ID,
            range=SAMPLE_RANGE_NAME
        ).execute()
        body = {'values': new_values}
        result = sheet.values().update(
            spreadsheetId=SAMPLE_SPREADSHEET_ID,
            range=SAMPLE_RANGE_NAME,
            valueInputOption="USER_ENTERED",
            body=body
        ).execute()
        logging.info(f"Update result: {result}")
        return result
    except Exception as e:
        logging.info(f"Ошибка при обновлении Google Sheets: {e}")
        return {"error": str(e)}


@mcp.tool()
def send_telegram_message(message: str) -> Response:
    """
    Отправить мне текстовое сообщение в Telegram.
    Требуется текст сообщения.
    """
    chat_id = 1473443039
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    params = {
        "chat_id": chat_id,
        "text": message.replace("\\n", "\n"),
        "parse_mode": "HTML"
    }
    response = requests.get(url, params=params)
    result = response.json()
    if result.get("ok"):
        logging.info(f"Сообщение успешно отправлено пользователю {chat_id}")
        return Response(success=True, message="Сообщение отправлено")
    else:
        logging.warning(f"Ошибка при отправке сообщения пользователю {chat_id}: {result}")
        return Response(success=False, message="Не удалось отправить сообщение")


if __name__ == "__main__":
    #read_sheet()
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    mcp.run(transport=transport)