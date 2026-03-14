"""
CK Deriv Bot — Risk Manager
إدارة المخاطر اليومية والتحكم في التداول
"""
import json
import os
import time
import config
import deriv_ws as ws

_state = {
    "daily_pnl":          0.0,
    "daily_trades":       0,
    "daily_wins":         0,
    "daily_losses":       0,
    "consecutive_losses": 0,
    "defensive_mode":     False,
    "paused":             False,
    "day_start_balance":  0.0,
    "last_reset_day":     "",
}


def _load():
    global _state
    if os.path.exists(config.STATE_FILE):
        try:
            _state.update(json.load(open(config.STATE_FILE)))
        except Exception:
            pass


def _save():
    json.dump(_state, open(config.STATE_FILE, "w"), indent=2)


def _reset_if_needed():
    today = time.strftime("%Y-%m-%d")
    if _state["last_reset_day"] != today:
        bal = ws.sync_get_balance()
        _state.update({
            "daily_pnl":          0.0,
            "daily_trades":       0,
            "daily_wins":         0,
            "daily_losses":       0,
            "consecutive_losses": 0,
            "defensive_mode":     False,
            "paused":             False,
            "day_start_balance":  bal,
            "last_reset_day":     today,
        })
        _save()
        print(f"[RISK] 📅 New day | Balance: ${bal:.2f}")


def initialize():
    _load()
    _reset_if_needed()


def can_trade(open_count: int) -> tuple[bool, str]:
    _reset_if_needed()
    if _state["paused"]:
        return False, "Bot paused"
    if open_count >= config.MAX_OPEN_TRADES:
        return False, f"Max trades ({config.MAX_OPEN_TRADES})"
    if _state["daily_pnl"] <= config.DAILY_LOSS_LIMIT:
        _state["paused"] = True
        _save()
        return False, f"Daily loss limit (${_state['daily_pnl']:.2f})"
    if _state["daily_pnl"] >= config.DAILY_PROFIT_TARGET:
        _state["paused"] = True
        _save()
        return False, f"Daily profit target (${_state['daily_pnl']:.2f}) 🎯"
    return True, "OK"


def record_result(pnl: float):
    _state["daily_pnl"]    = round(_state["daily_pnl"] + pnl, 2)
    _state["daily_trades"] += 1
    if pnl > 0:
        _state["daily_wins"]         += 1
        _state["consecutive_losses"]  = 0
        _state["defensive_mode"]      = False
    else:
        _state["daily_losses"]        += 1
        _state["consecutive_losses"]  += 1
        if _state["consecutive_losses"] >= config.DEFENSIVE_AFTER_SL:
            _state["defensive_mode"] = True
            print(f"[RISK] ⚠️ Defensive mode ON")
    _save()


def is_defensive() -> bool:
    return _state["defensive_mode"]


def get_summary() -> dict:
    return {
        "daily_pnl":          _state["daily_pnl"],
        "daily_trades":       _state["daily_trades"],
        "daily_wins":         _state["daily_wins"],
        "daily_losses":       _state["daily_losses"],
        "consecutive_losses": _state["consecutive_losses"],
        "defensive_mode":     _state["defensive_mode"],
    }


def pause():
    _state["paused"] = True
    _save()


def resume():
    _state["paused"] = False
    _save()


def save_trade_history(trade: dict):
    history = []
    if os.path.exists(config.HISTORY_FILE):
        try:
            history = json.load(open(config.HISTORY_FILE))
        except Exception:
            pass
    history.append({**trade, "closed_at": int(time.time())})
    json.dump(history, open(config.HISTORY_FILE, "w"), indent=2)
