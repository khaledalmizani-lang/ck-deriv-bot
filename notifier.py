"""
CK Deriv Bot — Notifier
إشعارات Telegram — نفس القناة
"""
import asyncio
import time
import config
from telegram import Bot

_bot = None

def _get_bot():
    global _bot
    if _bot is None:
        _bot = Bot(token=config.TELEGRAM_BOT_TOKEN)
    return _bot

def send(text: str, also_channel: bool = True):
    async def _send():
        bot = _get_bot()
        async with bot:
            await bot.send_message(chat_id=config.TELEGRAM_CHAT_ID, text=text, parse_mode="HTML")
            if also_channel and config.TELEGRAM_CHANNEL_ID:
                try:
                    await bot.send_message(chat_id=config.TELEGRAM_CHANNEL_ID, text=text, parse_mode="HTML")
                except Exception:
                    pass
    try:
        asyncio.run(_send())
    except Exception as e:
        print(f"[NOTIFY] {e}")

def ksa_time():
    return time.strftime("%I:%M %p", time.gmtime(time.time() + 10800))

def notify_online(balance: float, symbols: int):
    send(
        f"📊 <b>Deriv Bot Online</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Balance: <b>${balance:.2f}</b>\n"
        f"📈 Symbols: <b>{symbols}</b>\n"
        f"🎯 Strategy: MTF + EMA + RSI + MACD + AI\n"
        f"⚡ Virtual Trailing Stop: ON\n"
        f"🕐 {ksa_time()} KSA"
    )

def notify_open(symbol: str, direction: str, stake: float, multiplier: int,
                contract_id: int, rsi: float, confirmations: int,
                mtf_signals: dict, conviction: int, balance: float):
    emoji = "🟢" if direction == "BUY" else "🔴"
    mtf_str = " | ".join([f"{tf.replace('s','')}:{sig}" for tf, sig in mtf_signals.items()])
    send(
        f"{emoji} <b>{direction} • Deriv</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 <b>{symbol}</b>\n"
        f"💵 Stake: <b>${stake}</b> × {multiplier}\n"
        f"🔢 Ref: <b>{contract_id}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📉 RSI: <b>{rsi}</b>\n"
        f"✅ Confirms: <b>{confirmations}/5</b>\n"
        f"📊 MTF: {mtf_str}\n"
        f"🤖 AI: conviction:{conviction}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Balance: <b>${balance:.2f}</b>\n"
        f"🕐 {ksa_time()} KSA"
    )

def notify_close(symbol: str, direction: str, pnl: float,
                 reason: str, peak_profit: float, balance: float):
    emoji = "✅" if pnl >= 0 else "❌"
    sign  = "+" if pnl >= 0 else ""
    reason_map = {
        "TRAIL":    "🔄 Virtual Trailing Stop",
        "SL":       "🛑 Stop Loss",
        "MANUAL":   "👤 Manual",
        "DAILY":    "📊 Daily Limit",
    }
    send(
        f"{emoji} <b>CLOSED • Deriv</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📈 <b>{symbol}</b> {direction}\n"
        f"📊 PnL: <b>{sign}${pnl:.2f}</b>\n"
        f"🏆 Peak: <b>${peak_profit:.2f}</b>\n"
        f"📌 {reason_map.get(reason, reason)}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Balance: <b>${balance:.2f}</b>"
    )

def notify_daily_summary(summary: dict, balance: float):
    emoji = "🟢" if summary["daily_pnl"] >= 0 else "🔴"
    sign  = "+" if summary["daily_pnl"] >= 0 else ""
    send(
        f"📊 <b>Daily Summary • Deriv</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"{emoji} PnL: <b>{sign}${summary['daily_pnl']:.2f}</b>\n"
        f"✅ Wins: <b>{summary['daily_wins']}</b>\n"
        f"❌ Losses: <b>{summary['daily_losses']}</b>\n"
        f"📋 Total: <b>{summary['daily_trades']}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 Balance: <b>${balance:.2f}</b>"
    )

def notify_pause(reason: str):
    send(f"⏸️ <b>Deriv Bot Paused</b>\n📌 {reason}")

def notify_error(msg: str):
    send(f"⚠️ <b>Deriv Bot Error</b>\n{msg}")
