import threading
import time
from dhanhq import marketfeed
from trading.config import CLIENT_ID, ACCESS_TOKEN, logger
from trading.ltp_store import update_ltp

def get_instrument_tuples(security_ids):
    return [(marketfeed.NSE, str(sid), marketfeed.Ticker) for sid in security_ids]

def start_dhan_market_feed(security_ids):
    instruments = get_instrument_tuples(security_ids)
    data = marketfeed.DhanFeed(CLIENT_ID, ACCESS_TOKEN, instruments, version="v2")

    def run_feed():
        while True:
            try:
                logger.info("🌐 Starting WebSocket connection...")
                data.run_forever() 
                while True:
                    response = data.get_data()
                    if response and isinstance(response, dict):
                        sec_id = int(response.get("security_id", 0))
                        ltp = float(response.get("LTP", 0.0))
                        if sec_id and ltp:
                            update_ltp(sec_id, ltp)

            except Exception as e:
                logger.exception("⚠️ Error in Dhan WebSocket feed. Reconnecting in 5 seconds...")
                time.sleep(5)

    thread = threading.Thread(target=run_feed, daemon=True)
    thread.start()
