"""
功能：
1. 建立 Flask app
2. 啟動本機伺服器
"""

from app import create_app, socketio

# 使用 app/__init__.py 裡面的 create_app() 建立 Flask 應用程式
app = create_app()

if __name__ == "__main__":
    # debug=True：開發階段使用，程式修改後會自動重新載入
    # host="127.0.0.1"：只允許本機瀏覽器連線
    # port=5000：Flask 預設常用 port
    socketio.run(app, host="127.0.0.1", port=5000, debug=True)
