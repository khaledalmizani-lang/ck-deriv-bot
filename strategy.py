"""
CK Deriv Bot — Strategy
MTF Analysis + EMA9/21/50 + RSI + MACD + ATR
"""
import config
import deriv_ws as ws


# ── Indicators ────────────────────────────────────────────────────────────────

def calc_ema(closes: list, period: int) -> float | None:
    if len(closes) < period:
        return None
    k = 2 / (period + 1)
    ema = sum(closes[:period]) / period
    for p in closes[period:]:
        ema = p * k + ema * (1 - k)
    return round(ema, 6)


def calc_rsi(closes: list, period: int = 14) -> float | None:
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, period + 1):
        diff = closes[-i] - closes[-i - 1]
        (gains if diff > 0 else losses).append(abs(diff))
    avg_gain = sum(gains) / period if gains else 0
    avg_loss = sum(losses) / period if losses else 0
    if avg_loss == 0:
        return 100.0
    return round(100 - (100 / (1 + avg_gain / avg_loss)), 2)


def calc_macd(closes: list, fast=12, slow=26, signal=9) -> dict | None:
    if len(closes) < slow + signal:
        return None
    ema_fast = calc_ema(closes, fast)
    ema_slow = calc_ema(closes, slow)
    if ema_fast is None or ema_slow is None:
        return None
    macd_line = ema_fast - ema_slow
    # Signal line = EMA of MACD
    macd_values = []
    for i in range(slow, len(closes)):
        ef = calc_ema(closes[:i+1], fast)
        es = calc_ema(closes[:i+1], slow)
        if ef and es:
            macd_values.append(ef - es)
    if len(macd_values) < signal:
        return None
    signal_line = calc_ema(macd_values, signal)
    histogram = macd_line - (signal_line or 0)
    return {"macd": macd_line, "signal": signal_line, "histogram": round(histogram, 6)}


def calc_atr(candles: list, period: int = 14) -> float | None:
    if len(candles) < period + 1:
        return None
    trs = []
    for i in range(1, len(candles)):
        tr = max(
            candles[i]["high"] - candles[i]["low"],
            abs(candles[i]["high"] - candles[i - 1]["close"]),
            abs(candles[i]["low"] - candles[i - 1]["close"]),
        )
        trs.append(tr)
    return round(sum(trs[-period:]) / period, 6)


def calc_volatility(candles: list) -> float:
    """يقيس قوة التذبذب — كلما ارتفع كلما كان السوق أنسب"""
    if len(candles) < 10:
        return 0.0
    ranges = [c["high"] - c["low"] for c in candles[-10:]]
    return round(sum(ranges) / len(ranges), 6)


def detect_trend(closes: list) -> str:
    """يكتشف الاتجاه العام — UP/DOWN/SIDEWAYS"""
    if len(closes) < 20:
        return "SIDEWAYS"
    ema9  = calc_ema(closes, 9)
    ema21 = calc_ema(closes, 21)
    ema50 = calc_ema(closes, 50)
    price = closes[-1]
    if ema9 and ema21 and ema50:
        if price > ema9 > ema21 > ema50:
            return "UP"
        elif price < ema9 < ema21 < ema50:
            return "DOWN"
    return "SIDEWAYS"


# ── Single TF Analysis ────────────────────────────────────────────────────────

def analyze_timeframe(candles: list) -> dict:
    """يحلل timeframe واحد ويرجع الإشارة"""
    if len(candles) < 60:
        return {"signal": "HOLD", "confirmations": 0, "trend": "SIDEWAYS"}

    closes = [c["close"] for c in candles]
    price  = closes[-1]

    ema9  = calc_ema(closes, config.EMA_FAST)
    ema21 = calc_ema(closes, config.EMA_MID)
    ema50 = calc_ema(closes, config.EMA_SLOW)
    rsi   = calc_rsi(closes, config.RSI_PERIOD)
    macd  = calc_macd(closes)
    atr   = calc_atr(candles, config.ATR_PERIOD)
    trend = detect_trend(closes)

    if not all([ema9, ema21, ema50, rsi, macd, atr]):
        return {"signal": "HOLD", "confirmations": 0, "trend": trend}

    buy_confirms  = 0
    sell_confirms = 0

    # EMA Cross: EMA9 فوق EMA21
    if ema9 > ema21:
        buy_confirms += 1
    elif ema9 < ema21:
        sell_confirms += 1

    # EMA50 فلتر اتجاه
    if price > ema50:
        buy_confirms += 1
    elif price < ema50:
        sell_confirms += 1

    # RSI
    if rsi <= config.RSI_BUY:
        buy_confirms += 1
    elif rsi >= config.RSI_SELL:
        sell_confirms += 1

    # MACD Histogram
    if macd["histogram"] > 0:
        buy_confirms += 1
    elif macd["histogram"] < 0:
        sell_confirms += 1

    # اتجاه عام
    if trend == "UP":
        buy_confirms += 1
    elif trend == "DOWN":
        sell_confirms += 1

    signal = "HOLD"
    if buy_confirms >= config.MIN_CONFIRMATIONS and buy_confirms > sell_confirms:
        signal = "BUY"
    elif sell_confirms >= config.MIN_CONFIRMATIONS and sell_confirms > buy_confirms:
        signal = "SELL"

    return {
        "signal":       signal,
        "confirmations": max(buy_confirms, sell_confirms),
        "buy_confirms":  buy_confirms,
        "sell_confirms": sell_confirms,
        "trend":         trend,
        "ema9":  ema9,
        "ema21": ema21,
        "ema50": ema50,
        "rsi":   rsi,
        "macd":  macd,
        "atr":   atr,
        "price": price,
    }


# ── MTF Analysis ─────────────────────────────────────────────────────────────

def check_signal(symbol: str) -> dict:
    """
    يحلل الرمز عبر 3 timeframes ويرجع إشارة موحدة
    """
    result = {
        "signal": "HOLD",
        "reason": "",
        "mtf_signals": {},
        "rsi": None,
        "atr": None,
        "confirmations": 0,
    }

    signals = {}
    for tf in config.MTF_TIMEFRAMES:
        candles = ws.sync_get_candles(symbol, tf, count=150)
        if not candles:
            result["reason"] = f"No candles for {symbol} {tf}s"
            return result
        analysis = analyze_timeframe(candles)
        signals[tf] = analysis

    result["mtf_signals"] = {
        f"{tf}s": s["signal"] for tf, s in signals.items()
    }

    # تحقق من توافق الإشارات
    all_signals = [s["signal"] for s in signals.values()]

    if all(s == "BUY" for s in all_signals):
        # كل الفريمات صاعدة ✅
        main = signals[config.MTF_TIMEFRAMES[1]]  # 5m للتفاصيل
        result["signal"]       = "BUY"
        result["reason"]       = f"MTF BUY ✅ | RSI:{main['rsi']} | {main['trend']}"
        result["rsi"]          = main["rsi"]
        result["atr"]          = main["atr"]
        result["confirmations"] = main["confirmations"]

    elif all(s == "SELL" for s in all_signals):
        # كل الفريمات نازلة ✅
        main = signals[config.MTF_TIMEFRAMES[1]]
        result["signal"]       = "SELL"
        result["reason"]       = f"MTF SELL ✅ | RSI:{main['rsi']} | {main['trend']}"
        result["rsi"]          = main["rsi"]
        result["atr"]          = main["atr"]
        result["confirmations"] = main["confirmations"]

    else:
        result["reason"] = f"MTF conflict: {result['mtf_signals']}"

    return result


# ── Market Selector ───────────────────────────────────────────────────────────

def rank_markets() -> list:
    """
    يرتب الأسواق بناءً على:
    1. قوة التذبذب (ATR)
    2. وضوح الاتجاه
    3. قوة الإشارة
    """
    rankings = []
    for symbol in list(config.SYMBOLS.keys())[:8]:  # أسرع 8 فقط
        try:
            candles = ws.sync_get_candles(symbol, 300, count=50)  # 5m
            if not candles:
                continue
            vol   = calc_volatility(candles)
            closes = [c["close"] for c in candles]
            trend  = detect_trend(closes)
            atr    = calc_atr(candles) or 0
            score  = vol * (2 if trend != "SIDEWAYS" else 0.5)
            rankings.append({
                "symbol": symbol,
                "score":  score,
                "atr":    atr,
                "trend":  trend,
                "vol":    vol,
            })
        except Exception:
            continue

    rankings.sort(key=lambda x: x["score"], reverse=True)
    return rankings[:config.TOP_MARKETS_COUNT]
