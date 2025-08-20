import logging
from datetime import time
import os
from dotenv import load_dotenv
load_dotenv()

CLIENT_ID = os.getenv("CLIENT_ID")
ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
IS_PAPER_TRADING = False

ENTRY_TIME = time(9, 24, 59)
EXIT_TIME = time(15, 24, 59)
CHECK_INTERVAL = 1  

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("trading_bot.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger("trading_bot")