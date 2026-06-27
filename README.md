# AI FakeNews Shield：新聞可信度與來源追蹤平台

GitHub Repository：[kevin1009651/data_service_platform](https://github.com/kevin1009651/data_service_platform)

## 專案簡介

AI FakeNews Shield 是一套新聞可信度與來源追蹤資料服務平台。本系統不直接判斷新聞真假，而是透過來源資訊、日期、作者、標題風險詞、內容長度與來源權重，提供風險提示。

## 目前完成內容

第一階段完成：

1. Flask 專案骨架
2. SQLite 資料庫初始化
3. 新聞與來源資料表
4. 範例新聞資料 seed
5. 首頁新聞列表
6. 新聞詳細頁
7. REST API
8. Regex 清洗工具
9. 可信度風險分數計算
10. 基本測試檔案

## 啟動方式

本專案使用 uv、`pyproject.toml` 與 `uv.lock` 統一管理 Python 版本及套件。

安裝指定的 Python 並同步環境：

```bash
uv python install
uv sync --locked
```

建立範例資料：

```bash
uv run database/seed.py
```

啟動網站：

```bash
uv run main.py
```

瀏覽網站：

```text
http://127.0.0.1:5000
```

執行測試：

```bash
uv run pytest
```

## Linux Server 與 Docker

Linux 可使用 Gunicorn 的單一多執行緒 worker 啟動 Flask-SocketIO：

```bash
uv sync --locked
uv run gunicorn --workers 1 --threads 100 --bind 0.0.0.0:5000 main:app
```

也可以使用 Docker Compose 建立並在背景啟動服務：

```bash
docker compose up --build -d
docker compose ps
```

服務啟動後可由 `http://伺服器IP:5000` 存取。Compose 設定為
`restart: unless-stopped`，容器異常停止或伺服器重新啟動後會自動恢復服務。

## API 測試

所有新聞：

```text
http://127.0.0.1:5000/api/articles
```

搜尋新聞：

```text
http://127.0.0.1:5000/api/search?q=震驚
```

新聞來源：

```text
http://127.0.0.1:5000/api/sources
```

## 後續已完成功能

1. 使用者註冊與登入
2. 收藏新聞
3. Demo 新聞爬蟲
4. OpenCV 圖片分析
5. Flask-SocketIO 即時客服

即時客服需先登入，開啟導覽列的「即時客服」即可多人對話。訊息會即時廣播，並保存在 SQLite 的 `chat_messages` 資料表中；頁面會載入最近 50 筆紀錄。
