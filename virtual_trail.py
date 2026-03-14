"""
CK Deriv Bot — Virtual Trailing Stop
نظام قفل الأرباح البرمجي لـ Deriv Multipliers
"""
import time
import config
import deriv_ws as ws


class VirtualTrailingStop:
    """
    يراقب الصفقة ويغلقها لما الربح يرجع بنسبة معينة من القمة
    """

    def __init__(self, contract_id: int, symbol: str, direction: str, stake: float):
        self.contract_id = contract_id
        self.symbol      = symbol
        self.direction   = direction
        self.stake       = stake

        self.activated    = False    # هل فُعِّل الـ trailing؟
        self.peak_profit  = 0.0      # أعلى ربح وصلناه
        self.locked_profit = 0.0     # الربح المضمون
        self.entry_time   = time.time()
        self.close_triggered = False

        self.activate_threshold = stake * config.TRAIL_ACTIVATE_PCT  # مثلاً $1.5
        self.lock_threshold     = stake * config.TRAIL_LOCK_PCT       # مثلاً $0.75

    def check(self, current_profit: float) -> dict:
        """
        يفحص الربح الحالي ويقرر هل نغلق الصفقة
        يرجع: {"action": "HOLD"|"CLOSE", "reason": str}
        """
        # حدّث القمة
        if current_profit > self.peak_profit:
            self.peak_profit = current_profit
            # حدّث الربح المضمون
            self.locked_profit = self.peak_profit - self.lock_threshold

        # هل فعّلنا الـ trailing؟
        if not self.activated and current_profit >= self.activate_threshold:
            self.activated = True
            print(f"[TRAIL] ✅ Activated for {self.symbol} | Profit: ${current_profit:.2f}")

        if not self.activated:
            return {"action": "HOLD", "reason": f"Waiting to activate (${current_profit:.2f} < ${self.activate_threshold:.2f})"}

        # هل رجع الربح من القمة؟
        if current_profit <= self.locked_profit:
            return {
                "action": "CLOSE",
                "reason": f"Trail triggered! Peak:${self.peak_profit:.2f} → Now:${current_profit:.2f} → Close to lock ${self.locked_profit:.2f}",
            }

        return {
            "action": "HOLD",
            "reason": f"Peak:${self.peak_profit:.2f} | Now:${current_profit:.2f} | Lock:${self.locked_profit:.2f}",
        }

    def summary(self) -> str:
        status = "🟢 ACTIVE" if self.activated else "⏳ WAITING"
        return (f"{status} | Peak:${self.peak_profit:.2f} | "
                f"Lock:${self.locked_profit:.2f} | "
                f"Activate@${self.activate_threshold:.2f}")


class TrailManager:
    """
    يدير كل الـ Virtual Trailing Stops
    """

    def __init__(self):
        self._trails: dict[int, VirtualTrailingStop] = {}

    def add(self, contract_id: int, symbol: str, direction: str, stake: float):
        self._trails[contract_id] = VirtualTrailingStop(
            contract_id=contract_id,
            symbol=symbol,
            direction=direction,
            stake=stake,
        )
        print(f"[TRAIL] Added trail for {symbol} contract:{contract_id}")

    def remove(self, contract_id: int):
        self._trails.pop(contract_id, None)

    def check_all(self, open_trades: dict) -> list:
        """
        يفحص كل الصفقات ويرجع قائمة الصفقات اللي لازم تنغلق
        open_trades: {contract_id: trade_info}
        """
        to_close = []

        for contract_id, trail in list(self._trails.items()):
            if contract_id not in open_trades:
                self.remove(contract_id)
                continue

            # جلب الربح الحالي من Deriv
            try:
                details = ws.sync_get_contract_details(contract_id)
                if details is None:
                    continue
                current_profit = float(details.get("profit", 0))
                current_value  = float(details.get("bid_price", 0))
            except Exception as e:
                print(f"[TRAIL] Error getting details for {contract_id}: {e}")
                continue

            result = trail.check(current_profit)
            print(f"[TRAIL] {trail.symbol} | {result['reason']}")

            if result["action"] == "CLOSE":
                to_close.append({
                    "contract_id": contract_id,
                    "symbol":      trail.symbol,
                    "direction":   trail.direction,
                    "reason":      result["reason"],
                    "peak_profit": trail.peak_profit,
                    "current_profit": current_profit,
                })

        return to_close

    def has(self, contract_id: int) -> bool:
        return contract_id in self._trails

    def count(self) -> int:
        return len(self._trails)
