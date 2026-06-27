"""
database/db.py
所有 SQLite 操作集中放在這裡。

這樣做的好處：
1. 其他檔案不用重複寫 sqlite3.connect()
2. 以後資料庫路徑要改，只要改 config.py
3. 程式比較模組化，符合軟體工程專案結構
"""

import sqlite3
from contextlib import closing
from pathlib import Path

from config import DATABASE_PATH


def get_connection():
    """
    建立 SQLite 連線。

    row_factory = sqlite3.Row：
    讓查詢結果可以用欄位名稱存取，例如 row["title"]。
    """
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    初始化資料庫。
    如果資料表不存在，就依照 schema.sql 建立。
    """
    # 確保 database/ 資料夾存在
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

    schema_path = Path(__file__).resolve().parent / "schema.sql"

    with closing(get_connection()) as conn:
        schema_sql = schema_path.read_text(encoding="utf-8")
        conn.executescript(schema_sql)

        # 舊版資料庫的 chat_messages 尚無 user_id；保留既有訊息並就地升級。
        chat_columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(chat_messages)").fetchall()
        }
        if "user_id" not in chat_columns:
            conn.execute(
                "ALTER TABLE chat_messages "
                "ADD COLUMN user_id INTEGER REFERENCES users(id)"
            )
        conn.commit()


def query_all(sql, params=()):
    """
    執行 SELECT 查詢，回傳多筆資料。

    sql: SQL 查詢語句
    params: SQL 參數，避免 SQL injection
    """
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchall()


def query_one(sql, params=()):
    """
    執行 SELECT 查詢，回傳單筆資料。
    """
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, params)
        return cursor.fetchone()


def execute(sql, params=()):
    """
    執行 INSERT、UPDATE、DELETE。

    回傳 lastrowid：
    如果是 INSERT，可以取得新增資料的 id。
    """
    with closing(get_connection()) as conn:
        cursor = conn.execute(sql, params)
        conn.commit()
        return cursor.lastrowid


def execute_many(sql, params_list):
    """
    一次執行多筆 INSERT 或 UPDATE。
    適合 seed.py 建立多筆範例資料。
    """
    with closing(get_connection()) as conn:
        conn.executemany(sql, params_list)
        conn.commit()
