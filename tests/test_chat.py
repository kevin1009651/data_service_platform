"""Flask-SocketIO 即時客服的權限、廣播與 SQLite 測試。"""

from pathlib import Path
from uuid import uuid4

import pytest
from werkzeug.security import generate_password_hash

import database.db as db
from app import create_app, socketio


@pytest.fixture()
def app(monkeypatch):
    test_db = Path(__file__).parent / f"test_chat_{uuid4().hex}.db"
    monkeypatch.setattr(db, "DATABASE_PATH", test_db)

    test_app = create_app()
    test_app.config.update(TESTING=True)

    for username in ("alice", "bob"):
        db.execute(
            """
            INSERT INTO users (username, email, password_hash, role)
            VALUES (?, ?, ?, 'user')
            """,
            (username, f"{username}@example.com", generate_password_hash("test123")),
        )

    yield test_app
    test_db.unlink(missing_ok=True)


def login(client, username):
    return client.post(
        "/login",
        data={"account": username, "password": "test123"},
        follow_redirects=True,
    )


def event_payload(events, name):
    return next(event["args"][0] for event in events if event["name"] == name)


def test_chat_requires_login_for_page_and_socket(app):
    anonymous_http = app.test_client()
    response = anonymous_http.get("/chat")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]

    anonymous_socket = socketio.test_client(
        app, flask_test_client=anonymous_http
    )
    assert not anonymous_socket.is_connected()


def test_message_is_persisted_and_broadcast_to_multiple_users(app):
    alice_http = app.test_client()
    bob_http = app.test_client()
    login(alice_http, "alice")
    login(bob_http, "bob")

    alice_socket = socketio.test_client(app, flask_test_client=alice_http)
    bob_socket = socketio.test_client(app, flask_test_client=bob_http)
    assert alice_socket.is_connected()
    assert bob_socket.is_connected()
    alice_socket.get_received()
    bob_socket.get_received()

    # payload 內的 username 應被忽略，身分只能來自登入 session。
    alice_socket.emit(
        "send_message",
        {"username": "bob", "message": "大家好，這是即時測試。"},
    )

    alice_message = event_payload(alice_socket.get_received(), "new_message")
    bob_message = event_payload(bob_socket.get_received(), "new_message")
    assert alice_message == bob_message
    assert alice_message["username"] == "alice"
    assert alice_message["message"] == "大家好，這是即時測試。"

    saved = db.query_one(
        "SELECT user_id, username, message FROM chat_messages WHERE id = ?",
        (alice_message["id"],),
    )
    alice = db.query_one("SELECT id FROM users WHERE username = 'alice'")
    assert saved["user_id"] == alice["id"]
    assert saved["username"] == "alice"
    assert saved["message"] == "大家好，這是即時測試。"

    history = bob_http.get("/chat").get_data(as_text=True)
    assert "大家好，這是即時測試。" in history
    assert "alice" in history

    alice_socket.disconnect()
    bob_socket.disconnect()


def test_rejects_blank_and_oversized_messages(app):
    client = app.test_client()
    login(client, "alice")
    socket_client = socketio.test_client(app, flask_test_client=client)
    socket_client.get_received()

    socket_client.emit("send_message", {"message": "   "})
    blank_error = event_payload(socket_client.get_received(), "chat_error")
    assert "空白" in blank_error["message"]

    socket_client.emit("send_message", {"message": "a" * 501})
    length_error = event_payload(socket_client.get_received(), "chat_error")
    assert "500" in length_error["message"]
    assert db.query_one("SELECT COUNT(*) AS count FROM chat_messages")["count"] == 0
    socket_client.disconnect()
