import uuid
import time
import threading
from datetime import datetime
from trading.config import logger

def paper_place_order(symbol, direction, quantity, price, reason=""):
    order_id = str(uuid.uuid4())[:8]
    logger.info(
        f"[PAPER ORDER] ID: {order_id} | {direction} {quantity} shares of {symbol} @ {price:.2f} | Reason: {reason} | Time: {datetime.now().strftime('%H:%M:%S')}"
    )
    return order_id

def retry_api_call(func, max_retries=3, retry_delay=2, *args, **kwargs):
    for attempt in range(1, max_retries + 1):
        try:
            result = func(*args, **kwargs)
            return result
        except Exception as e:
            logger.warning(f"API call failed on attempt {attempt}: {e}")
            if attempt == max_retries:
                logger.error(f"Max retries reached for {func.__name__}.")
                raise
            time.sleep(retry_delay)

MAX_CALLS_PER_SECOND = 4
api_semaphore = threading.Semaphore(MAX_CALLS_PER_SECOND)
lock = threading.Lock()

def rate_limited_api_call(func, max_retries=5, retry_delay=1, *args, **kwargs):
    for attempt in range(1, max_retries + 1):
        with api_semaphore:
            with lock:
                time.sleep(1 / MAX_CALLS_PER_SECOND)

            try:
                result = func(*args, **kwargs)
                if isinstance(result, dict) and "error" in result and "rate" in result["error"].lower():
                    raise Exception("Rate limit hit")

                return result

            except Exception as e:
                if attempt == max_retries:
                    logger.error(f"Max retries reached for {func.__name__}: {e}")
                    raise
                logger.warning(f"Rate limit or error on attempt {attempt} for {func.__name__}: {e}")
                time.sleep(retry_delay * attempt)

