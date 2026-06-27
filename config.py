"""
config.py
集中管理專案設定。

把設定集中放在這裡，未來要改資料庫路徑、上傳資料夾或密鑰時，
不用到每個檔案裡面修改。
"""

from pathlib import Path

# 專案根目錄
BASE_DIR = Path(__file__).resolve().parent

# SQLite 資料庫路徑
DATABASE_PATH = BASE_DIR / "database" / "fakenews_shield.db"

# 上傳圖片存放位置
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
MAX_CONTENT_LENGTH = 8 * 1024 * 1024

# Flask session 使用的密鑰，正式上線不能用這個簡單值
SECRET_KEY = "dev-secret-key-change-me"

# 允許上傳的圖片副檔名
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg"}

# Google News RSS（台灣繁體中文）
NEWS_RSS_TOP_URL = "https://news.google.com/rss"
NEWS_RSS_SEARCH_URL = "https://news.google.com/rss/search"
NEWS_RSS_PARAMS = {"hl": "zh-TW", "gl": "TW", "ceid": "TW:zh-Hant"}
NEWS_FETCH_LIMIT = 12
NEWS_REQUEST_TIMEOUT = 10
NEWS_REFRESH_MINUTES = 30
