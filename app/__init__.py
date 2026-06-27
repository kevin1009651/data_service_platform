"""
app/__init__.py
Flask app 工廠。

功能：
1. 建立 Flask app
2. 初始化 SQLite 資料庫
3. 註冊一般網頁路由
4. 註冊 REST API 路由
5. 註冊登入系統 Flask-Login
"""

from flask import Flask
from flask_login import LoginManager
from flask_socketio import SocketIO

from config import MAX_CONTENT_LENGTH, SECRET_KEY, UPLOAD_FOLDER
from database.db import init_db


# threading 模式不依賴 eventlet，能在目前支援的 Python 版本穩定運作。
socketio = SocketIO(async_mode="threading")


def create_app():
    """建立並設定 Flask 應用程式。"""

    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="../static"
    )

    app.config["SECRET_KEY"] = SECRET_KEY
    app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

    init_db()

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message = "請先登入後再使用此功能。"
    login_manager.init_app(app)

    # 先載入事件處理器，再初始化 SocketIO；如此多個 app factory（例如測試）
    # 都會取得相同且完整的 handler 註冊。
    from app.chat import chat_bp
    socketio.init_app(app)

    from app.auth import User, auth_bp

    @login_manager.user_loader
    def load_user(user_id):
        """依照 session 內的 user_id 載入目前使用者。"""
        return User.get(user_id)

    app.register_blueprint(auth_bp)

    from app.vision import vision_bp
    app.register_blueprint(vision_bp)

    from app.routes import main_bp
    app.register_blueprint(main_bp)

    app.register_blueprint(chat_bp)

    from api.routes import api_bp
    app.register_blueprint(api_bp)

    return app
