import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
MAX_PARALLEL = int(os.getenv("MAX_PARALLEL", "3"))
YT_COOKIES = os.getenv("YT_COOKIES", "").strip() or None
PAGE_SIZE = 10
MAX_FILE_MB = 49  # Telegram bot limiti ~50 MB
DB_PATH = "cache.db"
