"""
CK Deriv Bot — WebSocket Client
اتصال لحظي بـ Deriv API
"""
import asyncio
import json
import time
import websockets
import config

_ws_conn   = None
_req_id    = 0
_pending   = {}
_authorized = False


def _next_id() -> int:
    global _req_id
    _req_id += 1
    return _req_id


async def _connect():
    global _ws_conn, _authorized
    _ws_conn = await websockets.connect(config.DERIV_WS_URL, ping_interval=30, ping_timeout=10)
    # Authorize
    resp = await _send_recv({"authorize": config.DERIV_API_TOKEN})
    if "error" in resp:
        raise Exception(f"Auth failed: {resp['error']['message']}")
    _authorized = True
    print(f"[WS] ✅ Connected & Authorized")
    return _ws_conn


async def _send_recv(payload: dict) -> dict:
    global _ws_conn
    if _ws_conn is None or _ws_conn.closed:
        await _connect()
    rid = _next_id()
    payload["req_id"] = rid
    await _ws_conn.send(json.dumps(payload))
    # انتظر الرد
    while True:
        msg = await asyncio.wait_for(_ws_conn.recv(), timeout=15)
        data = json.loads(msg)
        if data.get("req_id") == rid:
            return data
        # تجاهل الرسائل الأخرى


def sync_call(payload: dict) -> dict:
    return asyncio.run(_send_recv(payload))


async def get_candles(symbol: str, granularity: int, count: int = 100) -> list:
    """جلب الشموع — granularity بالثواني (60=1m, 300=5m, 900=15m)"""
    resp = await _send_recv({
        "ticks_history": symbol,
        "style":         "candles",
        "granularity":   granularity,
        "count":         count,
        "end":           "latest",
        "adjust_start_time": 1,
    })
    if "error" in resp:
        print(f"[WS] candles error {symbol}: {resp['error']['message']}")
        return []
    candles = resp.get("candles", [])
    return [{"open": c["open"], "high": c["high"], "low": c["low"], "close": c["close"], "epoch": c["epoch"]} for c in candles]


async def get_price(symbol: str) -> float | None:
    """جلب السعر الحالي"""
    resp = await _send_recv({"ticks": symbol, "subscribe": 0})
    if "error" in resp:
        return None
    tick = resp.get("tick", {})
    return tick.get("quote")


async def open_trade(symbol: str, direction: str, stake: float, multiplier: int, sl_amount: float) -> dict | None:
    """
    فتح صفقة Multiplier
    direction: 'BUY'=MULTUP, 'SELL'=MULTDOWN
    """
    contract_type = "MULTUP" if direction == "BUY" else "MULTDOWN"

    # Proposal أولاً
    proposal = await _send_recv({
        "proposal": 1,
        "contract_type": contract_type,
        "symbol":        symbol,
        "amount":        stake,
        "basis":         "stake",
        "currency":      "USD",
        "multiplier":    multiplier,
        "limit_order":   {"stop_loss": round(sl_amount, 2)},
    })

    if "error" in proposal:
        print(f"[WS] proposal error {symbol}: {proposal['error']['message']}")
        return None

    proposal_id = proposal["proposal"]["id"]
    ask_price   = proposal["proposal"]["ask_price"]

    # شراء العقد
    buy_resp = await _send_recv({
        "buy":   proposal_id,
        "price": ask_price,
    })

    if "error" in buy_resp:
        print(f"[WS] buy error {symbol}: {buy_resp['error']['message']}")
        return None

    buy = buy_resp.get("buy", {})
    print(f"[WS] ✅ Opened {direction} {symbol} @ {buy.get('buy_price')} Contract: {buy.get('contract_id')}")
    return {
        "contract_id":   buy.get("contract_id"),
        "transaction_id": buy.get("transaction_id"),
        "entry_price":   buy.get("buy_price"),
        "symbol":        symbol,
        "direction":     direction,
        "stake":         stake,
        "multiplier":    multiplier,
    }


async def close_trade(contract_id: int) -> dict | None:
    """إغلاق صفقة مفتوحة"""
    resp = await _send_recv({
        "sell":  contract_id,
        "price": 0,
    })
    if "error" in resp:
        print(f"[WS] close error {contract_id}: {resp['error']['message']}")
        return None
    sell = resp.get("sell", {})
    print(f"[WS] ✅ Closed {contract_id} @ {sell.get('sold_for')}")
    return {"sold_for": sell.get("sold_for"), "contract_id": contract_id}


async def get_open_contracts() -> list:
    """جلب كل العقود المفتوحة"""
    resp = await _send_recv({
        "portfolio": 1,
        "contract_type": ["MULTUP", "MULTDOWN"],
    })
    if "error" in resp:
        return []
    return resp.get("portfolio", {}).get("contracts", [])


async def get_contract_details(contract_id: int) -> dict | None:
    """جلب تفاصيل عقد"""
    resp = await _send_recv({
        "proposal_open_contract": 1,
        "contract_id": contract_id,
    })
    if "error" in resp:
        return None
    return resp.get("proposal_open_contract")


async def get_balance() -> float:
    """جلب الرصيد"""
    resp = await _send_recv({"balance": 1})
    if "error" in resp:
        return 0.0
    return float(resp.get("balance", {}).get("balance", 0))


# Sync versions
def sync_get_candles(symbol, granularity, count=100):
    return asyncio.run(get_candles(symbol, granularity, count))

def sync_get_price(symbol):
    return asyncio.run(get_price(symbol))

def sync_open_trade(symbol, direction, stake, multiplier, sl_amount):
    return asyncio.run(open_trade(symbol, direction, stake, multiplier, sl_amount))

def sync_close_trade(contract_id):
    return asyncio.run(close_trade(contract_id))

def sync_get_open_contracts():
    return asyncio.run(get_open_contracts())

def sync_get_contract_details(contract_id):
    return asyncio.run(get_contract_details(contract_id))

def sync_get_balance():
    return asyncio.run(get_balance())
