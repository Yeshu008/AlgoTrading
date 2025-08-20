from readerwriterlock import rwlock
from trading.config import logger

ltp_store = {}
lock = rwlock.RWLockFair()

def update_ltp(sec_id, ltp):
    with lock.gen_wlock():
        ltp_store[sec_id] = ltp

def get_ltp(sec_id):
    try:
        with lock.gen_rlock():
            return ltp_store.get(sec_id, 0.0)
    except Exception as e:
        logger.error(f"Error getting LTP for {sec_id}: {e}")
        return 0.0
