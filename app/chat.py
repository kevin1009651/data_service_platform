"""需要登入的 Flask-SocketIO 即時客服。"""

from flask import Blueprint, render_template
from flask_login import current_user, login_required
from flask_socketio import emit

from app import socketio
from database.db import execute, query_all, query_one


chat_bp = Blueprint("chat", __name__)
MAX_MESSAGE_LENGTH = 500
HISTORY_LIMIT = 50


def _serialize_message(row):
    """將 SQLite row 轉成前端可直接使用的訊息格式。"""
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "username": row["username"],
        "message": row["message"],
        "created_at": row["created_at"],
    }


@chat_bp.route("/chat")
@login_required
def chat_page():
    """顯示最近的客服訊息，較舊訊息排在前面。"""
    rows = query_all(
        """
        SELECT id, user_id, username, message, created_at
        FROM chat_messages
        ORDER BY id DESC
        LIMIT ?
        """,
        (HISTORY_LIMIT,),
    )
    messages = [_serialize_message(row) for row in reversed(rows)]
    return render_template("chat.html", messages=messages)


@socketio.on("connect")
def handle_connect(auth=None):
    """拒絕沒有有效 Flask-Login session 的 Socket 連線。"""
    if not current_user.is_authenticated:
        return False

    emit(
        "chat_ready",
        {"username": current_user.username, "message": "客服聊天室已連線"},
    )


@socketio.on("send_message")
def handle_send_message(payload):
    """驗證、儲存訊息，並即時廣播給所有已連線的使用者。"""
    if not current_user.is_authenticated:
        emit("chat_error", {"message": "登入狀態已失效，請重新登入。"})
        return

    if not isinstance(payload, dict):
        emit("chat_error", {"message": "訊息格式不正確。"})
        return

    message = payload.get("message", "")
    if not isinstance(message, str):
        emit("chat_error", {"message": "訊息格式不正確。"})
        return

    message = message.strip()
    if not message:
        emit("chat_error", {"message": "訊息不能是空白。"})
        return

    if len(message) > MAX_MESSAGE_LENGTH:
        emit(
            "chat_error",
            {"message": f"訊息不能超過 {MAX_MESSAGE_LENGTH} 個字元。"},
        )
        return

    message_id = execute(
        """
        INSERT INTO chat_messages (user_id, username, message)
        VALUES (?, ?, ?)
        """,
        (int(current_user.id), current_user.username, message),
    )
    row = query_one(
        """
        SELECT id, user_id, username, message, created_at
        FROM chat_messages
        WHERE id = ?
        """,
        (message_id,),
    )

    emit("new_message", _serialize_message(row), broadcast=True)
