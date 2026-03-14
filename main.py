"""
CK Deriv Bot — Main Loop
Deriv Multipliers | MTF + EMA + RSI + MACD + Virtual Trailing Stop + AI
"""
import time
import json
import os
import sys

import config
import deriv_ws as ws
import strategy
import ai_analyst
import risk_manager as risk
import virtual_trail
import notifier

# ── State ─────────────────────────────────────────────────────────────────────
_open_trades: dict[int, dict] = {}   # contract_id → trade info
_cooldowns:   dict[str, float] = {}  # symbol → timestamp
_trail_mgr    = virtual_trail.TrailManager()
_loop_count   = 0


def _ts():
    return time.strftime("%H:%M:%S", time.gmtime(time.time() + 10800))


def _in_cooldown(symbol: str) -> bool:
    return time.time() < _cooldowns.get(symbol, 0)


def _set_cooldown(symbol: str):
    _cooldowns[symbol] = time.time() + config.COOLDOWN_SECONDS


def _save_trades():
    data = list(_open_trades.values())
    json.dump(data, open(config.TRADES_FILE, "w"), indent=2)


def _load_trades():
    if not os.path.exists(config.TRADES_FILE):
        return
    try:
        saved = json.load(open(config.TRADES_FILE))
        # تحقق من Deriv
        open_contracts = ws.sync_get_open_contracts()
        deriv_ids = {c["contract_id"] for c in open_contracts}
        for t in saved:
            cid = t.get("contract_id")
            if cid and cid in deriv_ids:
                _open_trades[cid] = t
                _trail_mgr.add(cid, t["symbol"], t["direction"], t["stake"])
        print(f"[{_ts()}] [TRADES] Restored {len(_open_trades)} open trades")
    except Exception as e:
        print(f"[TRADES] Load error: {e}")


def monitor_open_trades():
    """يراقب الصفقات المفتوحة ويطبّق Virtual Trailing Stop"""
    if not _open_trades:
        return

    # فحص Virtual Trailing Stop
    to_close = _trail_mgr.check_all(_open_trades)

    for close_info in to_close:
        cid    = close_info["contract_id"]
        symbol = close_info["symbol"]
        pnl    = close_info["current_profit"]
        peak   = close_info["peak_profit"]

        print(f"[{_ts()}] [TRAIL CLOSE] {symbol} | {close_info['reason']}")

        result = ws.sync_close_trade(cid)
        if result:
            actual_pnl = float(result.get("sold_for", 0)) - _open_trades[cid]["stake"]
            risk.record_result(actual_pnl)
            notifier.notify_close(
                symbol=symbol,
                direction=_open_trades[cid]["direction"],
                pnl=actual_pnl,
                reason="TRAIL",
                peak_profit=peak,
                balance=ws.sync_get_balance(),
            )
            risk.save_trade_history({**_open_trades[cid], "pnl": actual_pnl, "close_reason": "TRAIL"})
            _trail_mgr.remove(cid)
            _open_trades.pop(cid, None)
            _save_trades()

    # طباعة حالة الصفقات المفتوحة
    for cid, trade in list(_open_trades.items()):
        try:
            details = ws.sync_get_contract_details(cid)
            if details is None:
                # العقد انغلق على Deriv (بالـ SL)
                pnl = trade.get("last_pnl", -trade["stake"])
                risk.record_result(pnl)
                notifier.notify_close(
                    symbol=trade["symbol"],
                    direction=trade["direction"],
                    pnl=pnl,
                    reason="SL",
                    peak_profit=0,
                    balance=ws.sync_get_balance(),
                )
                risk.save_trade_history({**trade, "pnl": pnl, "close_reason": "SL"})
                _trail_mgr.remove(cid)
                _open_trades.pop(cid, None)
                _save_trades()
                continue

            profit = float(details.get("profit", 0))
            _open_trades[cid]["last_pnl"] = profit
            print(f"[{_ts()}] [OPEN] {trade['symbol']} {trade['direction']} PnL:${profit:+.2f} | {_trail_mgr._trails.get(cid, None) and _trail_mgr._trails[cid].summary() or ''}")
        except Exception as e:
            print(f"[{_ts()}] [MONITOR ERROR] {cid}: {e}")


def scan_signals():
    """يفحص الأسواق ويدخل الصفقات"""
    can, reason = risk.can_trade(len(_open_trades))
    if not can:
        print(f"[{_ts()}] [SKIP] {reason}")
        return

    # اختر أفضل الأسواق
    try:
        ranked = strategy.rank_markets()
        print(f"[{_ts()}] [MARKETS] Top: {[(r['symbol'], r['trend']) for r in ranked]}")
    except Exception as e:
        print(f"[{_ts()}] [RANK ERROR] {e}")
        ranked = [{"symbol": s} for s in list(config.SYMBOLS.keys())[:3]]

    open_symbols = {t["symbol"] for t in _open_trades.values()}

    for market in ranked:
        symbol = market["symbol"]

        if _in_cooldown(symbol) or symbol in open_symbols:
            continue

        # فحص الإشارة
        try:
            sig = strategy.check_signal(symbol)
        except Exception as e:
            print(f"[{_ts()}] [SIGNAL ERROR] {symbol}: {e}")
            continue

        if sig["signal"] == "HOLD":
            print(f"[{_ts()}] [HOLD] {symbol} — {sig['reason']}")
            continue

        print(f"[{_ts()}] [SIGNAL] {symbol} {sig['signal']} — {sig['reason']}")

        # AI Analysis
        try:
            main_tf_analysis = strategy.analyze_timeframe(
                ws.sync_get_candles(symbol, 300, count=150)
            )
            ai = ai_analyst.analyze_signal(
                symbol=symbol,
                direction=sig["signal"],
                rsi=sig["rsi"],
                atr=sig["atr"],
                confirmations=sig["confirmations"],
                mtf_signals=sig["mtf_signals"],
                trend=main_tf_analysis.get("trend", ""),
            )
        except Exception as e:
            print(f"[{_ts()}] [AI ERROR] {e}")
            ai = {"verdict": "APPROVE", "conviction": 5, "risk": 5, "reason": str(e)}

        if ai["verdict"] == "REJECT":
            print(f"[{_ts()}] [AI REJECT] {symbol} — {ai['reason']}")
            _set_cooldown(symbol)
            continue

        # إعدادات الرمز
        sym_config = config.SYMBOLS.get(symbol, {})
        stake      = sym_config.get("stake", 5)
        multiplier = sym_config.get("multiplier", 100)

        # فتح الصفقة
        try:
            trade = ws.sync_open_trade(
                symbol=symbol,
                direction=sig["signal"],
                stake=stake,
                multiplier=multiplier,
                sl_amount=config.SL_AMOUNT,
            )
        except Exception as e:
            print(f"[{_ts()}] [OPEN ERROR] {symbol}: {e}")
            _set_cooldown(symbol)
            continue

        if trade is None:
            _set_cooldown(symbol)
            continue

        # حفظ الصفقة
        cid = trade["contract_id"]
        trade_info = {
            **trade,
            "rsi":          sig["rsi"],
            "atr":          sig["atr"],
            "confirmations": sig["confirmations"],
            "conviction":   ai["conviction"],
            "opened_at":    int(time.time()),
            "last_pnl":     0.0,
        }
        _open_trades[cid] = trade_info
        _trail_mgr.add(cid, symbol, sig["signal"], stake)
        _save_trades()

        # إشعار Telegram
        notifier.notify_open(
            symbol=symbol,
            direction=sig["signal"],
            stake=stake,
            multiplier=multiplier,
            contract_id=cid,
            rsi=sig["rsi"] or 0,
            confirmations=sig["confirmations"],
            mtf_signals=sig["mtf_signals"],
            conviction=ai["conviction"],
            balance=ws.sync_get_balance(),
        )

        _set_cooldown(symbol)
        time.sleep(2)


def main():
    print("=" * 55)
    print("  CK Deriv Bot — Starting...")
    print("=" * 55)

    if not config.DERIV_API_TOKEN:
        print("[ERROR] DERIV_API_TOKEN not set!")
        sys.exit(1)

    # تهيئة
    risk.initialize()
    _load_trades()

    # جلب الرصيد
    try:
        balance = ws.sync_get_balance()
    except Exception as e:
        print(f"[ERROR] Cannot connect to Deriv: {e}")
        sys.exit(1)

    print(f"[{_ts()}] Balance: ${balance:.2f}")
    print(f"[{_ts()}] Symbols: {len(config.SYMBOLS)}")
    print(f"[{_ts()}] Max trades: {config.MAX_OPEN_TRADES} | Stake: $5 | x100")
    print(f"[{_ts()}] Virtual Trailing: activate@{config.TRAIL_ACTIVATE_PCT*100:.0f}% lock@{config.TRAIL_LOCK_PCT*100:.0f}%")

    notifier.notify_online(balance, len(config.SYMBOLS))

    global _loop_count

    while True:
        try:
            _loop_count += 1

            # مراقبة الصفقات
            if _open_trades:
                monitor_open_trades()

            # فحص الإشارات
            scan_signals()

            # ملخص كل 60 دورة
            if _loop_count % 60 == 0:
                summary = risk.get_summary()
                bal = ws.sync_get_balance()
                print(f"[{_ts()}] 💰${bal:.2f} | PnL:${summary['daily_pnl']:+.2f} | "
                      f"W:{summary['daily_wins']} L:{summary['daily_losses']} | "
                      f"Open:{len(_open_trades)}")

            # ملخص يومي كل 1440 دورة (24 ساعة تقريباً)
            if _loop_count % 1440 == 0:
                summary = risk.get_summary()
                bal = ws.sync_get_balance()
                notifier.notify_daily_summary(summary, bal)

        except KeyboardInterrupt:
            print(f"\n[{_ts()}] Stopped by user")
            break
        except Exception as e:
            print(f"[{_ts()}] [ERROR] {e}")
            notifier.notify_error(str(e))
            time.sleep(30)
            continue

        time.sleep(config.LOOP_INTERVAL)


if __name__ == "__main__":
    main()
