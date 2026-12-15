import math

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.bot.formatting import NAME_MAX, esc

APP_PATH = "/wc/"
MAGIC_PATH = "/auth/magic/"
MAGIC_TOKEN_PARAM = "t"

RESERVED = "Questo bot è riservato al gruppo."
UNVERIFIED = "Non riesco a verificare la tua iscrizione al gruppo, riprova tra poco."
FAILED = "Ops, qualcosa si è inceppato. Riprova tra poco."
HELP = (
    "Comandi:\n"
    "/app — apri l'app\n"
    "/login — link per entrare dal browser\n"
    "\n"
    "Il resto lo fai nell'app 💩"
)
LOGIN_READY = (
    "🔑 Ecco il tuo link per entrare dal browser.\nScade tra 5 minuti e funziona una sola volta."
)
APP_BUTTON = "Apri Timeshit"
LOGIN_BUTTON = "Entra dal browser"


def welcome(first_name: str | None) -> str:
    greeting = f"Ciao {esc(first_name, NAME_MAX)}!" if first_name and esc(first_name) else "Ciao!"
    return f"{greeting} 🚽 Qui si flusha con stile: registra le sessioni e scala la classifica."


def throttled(retry_after_s: float) -> str:
    minutes = max(1, math.ceil(retry_after_s / 60))
    unit = "minuto" if minutes == 1 else "minuti"
    return f"Troppi link in poco tempo. Riprova tra {minutes} {unit}."


def app_keyboard(origin: str) -> InlineKeyboardMarkup:
    url = origin.rstrip("/") + APP_PATH
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=APP_BUTTON, web_app=WebAppInfo(url=url))]]
    )


def magic_url(origin: str, token: str) -> str:
    # The web app reads the token from the fragment (never sent to servers or logs) and strips it.
    return f"{origin.rstrip('/')}{MAGIC_PATH}#{MAGIC_TOKEN_PARAM}={token}"


def login_keyboard(origin: str, token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=LOGIN_BUTTON, url=magic_url(origin, token))]]
    )
