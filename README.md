# AI FakeNews Shield：新聞可信度與來源追蹤平台

GitHub Repository：https://github.com/kevin1009651/data_service_platform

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

建立虛擬環境：

```bash
python -m venv .venv
```

Windows PowerShell 啟動虛擬環境：

```bash
.venv\Scripts\activate
```

安裝套件：

```bash
pip install -r requirements.txt
```

建立範例資料：

```bash
python database/seed.py
```

啟動網站：

```bash
python main.py
```

瀏覽網站：

```text
http://127.0.0.1:5000
```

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
