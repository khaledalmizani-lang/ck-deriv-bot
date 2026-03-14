"""
CK Deriv Bot — Configuration
Deriv Multipliers | MTF + EMA + RSI + MACD + Virtual Trailing Stop
"""
import os

# ── Deriv API ─────────────────────────────────────────────────────────────────
DERIV_APP_ID    = os.getenv("DERIV_APP_ID", "1089")
DERIV_API_TOKEN = os.getenv("DERIV_API_TOKEN", "")
DERIV_WS_URL    = f"wss://ws.binaryws.com/websockets/v3?app_id={DERIV_APP_ID}"

# ── Telegram ──────────────────────────────────────────────────────────────────
TELEGRAM_BOT_TOKEN  = os.getenv("TELEGRAM_BOT_TOKEN", "8604902841:AAGI54S3vDtFSfsgjPxZ4c5CvFtdi9_-YTI")
TELEGRAM_CHAT_ID    = os.getenv("TELEGRAM_CHAT_ID", "6440310690")
TELEGRAM_CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "-1003848131722")

# ── Anthropic AI ──────────────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
AI_ENABLED        = True
AI_MIN_CONVICTION = 6
AI_MAX_RISK       = 7

# ── Markets ───────────────────────────────────────────────────────────────────
SYMBOLS = {
    # Forex
    "frxEURUSD": {"name": "EUR/USD",  "stake": 5, "multiplier": 100},
    "frxGBPUSD": {"name": "GBP/USD",  "stake": 5, "multiplier": 100},
    "frxUSDJPY": {"name": "USD/JPY",  "stake": 5, "multiplier": 100},
    "frxAUDUSD": {"name": "AUD/USD",  "stake": 5, "multiplier": 100},
    "frxUSDCAD": {"name": "USD/CAD",  "stake": 5, "multiplier": 100},
    "frxEURGBP": {"name": "EUR/GBP",  "stake": 5, "multiplier": 100},
    # Commodities
    "frxXAUUSD": {"name": "XAU/USD",  "stake": 5, "multiplier": 100},
    "frxXAGUSD": {"name": "XAG/USD",  "stake": 5, "multiplier": 100},
    "frxBROUSD": {"name": "OIL/USD",  "stake": 5, "multiplier": 100},
    # Crypto
    "cryBTCUSD": {"name": "BTC/USD",  "stake": 5, "multiplier": 100},
    "cryETHUSD": {"name": "ETH/USD",  "stake": 5, "multiplier": 100},
    # Synthetic
    "R_75":      {"name": "V75",      "stake": 5, "multiplier": 100},
    "R_100":     {"name": "V100",     "stake": 5, "multiplier": 100},
    "1HZ75V":    {"name": "V75(1s)",  "stake": 5, "multiplier": 100},
    "1HZ100V":   {"name": "V100(1s)", "stake": 5, "multiplier": 100},
}

# ── Trade Settings ────────────────────────────────────────────────────────────
MAX_OPEN_TRADES    = 3
COOLDOWN_SECONDS   = 300   # 5 دقائق بين صفقات نفس الرمز
LOOP_INTERVAL      = 10    # ثواني

# ── Risk Management ───────────────────────────────────────────────────────────
DAILY_LOSS_LIMIT    = -15.0  # دولار — يوقف البوت
DAILY_PROFIT_TARGET = 30.0   # دولار — يوقف البوت
DEFENSIVE_AFTER_SL  = 2      # خسارتين متتاليتين → defensive mode

# ── Stop Loss (Dollar Amount) ─────────────────────────────────────────────────
SL_AMOUNT = 3.5   # دولار (70% من الـ stake)

# ── Virtual Trailing Stop ─────────────────────────────────────────────────────
TRAIL_ACTIVATE_PCT  = 0.30   # يفعّل الـ trailing لما الربح يصل 30% من الـ stake
TRAIL_LOCK_PCT      = 0.15   # يقفل لما الربح يرجع 15% من القمة
TRAIL_CHECK_INTERVAL = 2     # ثواني بين كل فحص

# ── MTF Settings ─────────────────────────────────────────────────────────────
MTF_TIMEFRAMES     = [60, 300, 900]   # 1m, 5m, 15m بالثواني
MTF_REQUIRED       = 3                # لازم يتوافق الـ 3 فريمات

# ── Indicators ───────────────────────────────────────────────────────────────
EMA_FAST   = 9
EMA_MID    = 21
EMA_SLOW   = 50
RSI_PERIOD = 14
RSI_BUY    = 40
RSI_SELL   = 60
MACD_FAST  = 12
MACD_SLOW  = 26
MACD_SIG   = 9
ATR_PERIOD = 14
MIN_CONFIRMATIONS = 3   # أقل عدد تأكيدات للدخول

# ── Market Selection ──────────────────────────────────────────────────────────
TOP_MARKETS_COUNT = 3   # يختار أفضل 3 أسواق للتداول

# ── Files ─────────────────────────────────────────────────────────────────────
STATE_FILE   = "deriv_state.json"
HISTORY_FILE = "deriv_history.json"
TRADES_FILE  = "deriv_trades.json"
