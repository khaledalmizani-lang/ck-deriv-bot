"""
CK Deriv Bot — AI Analyst
تحليل Market Structure + قرار Approve/Reject
"""
import json
import config


def analyze_signal(symbol: str, direction: str, rsi: float | None,
                   atr: float | None, confirmations: int,
                   mtf_signals: dict, trend: str = "") -> dict:
    """
    يحلل الإشارة ويرجع:
    {verdict: APPROVE|REJECT, conviction: int, risk: int, reason: str}
    """
    # بدون AI — تحليل منطقي محلي
    if not config.AI_ENABLED or not config.ANTHROPIC_API_KEY:
        return _local_analysis(symbol, direction, rsi, atr, confirmations, mtf_signals)

    try:
        import urllib.request, ssl
        ctx = ssl.create_default_context()

        mtf_str = " | ".join([f"{tf}:{sig}" for tf, sig in mtf_signals.items()])
        prompt = f"""You are an elite derivatives trader analyzing Deriv Multipliers signals.

Symbol: {symbol}
Direction: {direction}
RSI: {rsi}
ATR: {atr}
Confirmations: {confirmations}/5
MTF: {mtf_str}
Trend: {trend}

Analyze market structure, liquidity zones, and signal quality.
Respond ONLY with JSON (no markdown):
{{"verdict":"APPROVE","conviction":8,"risk":3,"reason":"brief reason max 15 words"}}

Rules:
- REJECT if sideways market or weak confirmations (<3)
- REJECT if RSI extreme divergence
- conviction 1-10, risk 1-10"""

        data = json.dumps({
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 100,
            "messages": [{"role": "user", "content": prompt}]
        }).encode()

        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=data,
            headers={
                "Content-Type": "application/json",
                "x-api-key": config.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            body = json.loads(resp.read())
            text = body["content"][0]["text"].strip().replace("```json", "").replace("```", "")
            result = json.loads(text)
            conviction = int(result.get("conviction", 5))
            risk       = int(result.get("risk", 5))
            verdict    = result.get("verdict", "APPROVE")
            if conviction < config.AI_MIN_CONVICTION or risk > config.AI_MAX_RISK:
                verdict = "REJECT"
            print(f"[AI] {symbol} {direction} → {verdict} (C:{conviction} R:{risk})")
            return {"verdict": verdict, "conviction": conviction, "risk": risk, "reason": result.get("reason", "")}

    except Exception as e:
        print(f"[AI] Error: {e} — using local analysis")
        return _local_analysis(symbol, direction, rsi, atr, confirmations, mtf_signals)


def _local_analysis(symbol: str, direction: str, rsi: float | None,
                    atr: float | None, confirmations: int,
                    mtf_signals: dict) -> dict:
    """تحليل محلي بدون AI"""
    conviction = min(confirmations * 2, 10)
    risk = 5

    # رفع الـ risk لو السوق ضعيف
    if rsi is not None:
        if direction == "BUY" and rsi > 55:
            risk += 2
        elif direction == "SELL" and rsi < 45:
            risk += 2

    # تأكد من توافق MTF
    signals_list = list(mtf_signals.values())
    if len(set(signals_list)) > 1:  # مو كلهم نفس الاتجاه
        return {"verdict": "REJECT", "conviction": conviction, "risk": 9, "reason": "MTF conflict"}

    # السوق العرضي
    if "HOLD" in signals_list:
        return {"verdict": "REJECT", "conviction": conviction, "risk": 8, "reason": "Sideways market"}

    verdict = "APPROVE" if (conviction >= config.AI_MIN_CONVICTION and risk <= config.AI_MAX_RISK) else "REJECT"
    print(f"[AI-LOCAL] {symbol} {direction} → {verdict} (C:{conviction} R:{risk})")
    return {"verdict": verdict, "conviction": conviction, "risk": risk, "reason": "Local analysis"}
