import json
import threading
from websocket import WebSocketApp
from trading.config import CLIENT_ID, ACCESS_TOKEN, logger
from trading.ltp_store import update_ltp


def start_websocket_v2(security_ids):
    ws_url = f"wss://api-feed.dhan.co?version=2&token={ACCESS_TOKEN}&clientId={CLIENT_ID}&authType=2"

    def on_message(ws, message):
        try:
            msg = json.loads(message)
            if msg.get("msg_type") == "ltp":
                for item in msg.get("data", []):
                    sec_id = int(item["security_id"])
                    ltp = item["last_traded_price"]
                    update_ltp(sec_id, ltp)
                    logger.debug(f"LTP updated for {sec_id}: {ltp}")
        except Exception as e:
            logger.exception("WebSocket on_message error")

    def on_error(ws, error):
        logger.error(f"WebSocket error: {error}")

    def on_close(ws, code, reason):
        logger.warning(f"WebSocket closed: {code}, Reason: {reason}")

    def on_open(ws):
        logger.info("WebSocket connected")

        subscribed_symbols = [
            {"ExchangeSegment": "NSE_EQ", "SecurityId": str(sid)}
            for sid in security_ids
        ]

        subscription_msg = {
            "RequestCode": 15,
            "InstrumentCount": len(subscribed_symbols),
            "InstrumentList": subscribed_symbols
        }

        ws.send(json.dumps(subscription_msg))
        logger.info(f"Subscribed to LTP for {len(subscribed_symbols)} instruments.")

    def run():
        ws = WebSocketApp(
            ws_url,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close
        )
        ws.run_forever()

    for sid in security_ids:
        update_ltp(sid, 0.0)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
