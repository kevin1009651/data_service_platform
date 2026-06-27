document.addEventListener("DOMContentLoaded", () => {
    const chatCard = document.querySelector(".chat-card");
    if (!chatCard) return;

    const form = document.querySelector("#chat-form");
    const input = document.querySelector("#chat-input");
    const messages = document.querySelector("#chat-messages");
    const status = document.querySelector("#chat-status");
    const errorBox = document.querySelector("#chat-error");
    const counter = document.querySelector("#chat-counter");
    const currentUser = chatCard.dataset.currentUser;

    const setStatus = (text, className) => {
        status.textContent = text;
        status.className = `connection-status ${className}`;
    };

    const showError = (text) => {
        errorBox.textContent = text;
        errorBox.hidden = false;
    };

    const appendMessage = (item) => {
        document.querySelector("#empty-chat")?.remove();

        const article = document.createElement("article");
        article.className = "chat-message";
        if (item.username === currentUser) article.classList.add("mine");
        article.dataset.messageId = item.id;

        const meta = document.createElement("div");
        meta.className = "chat-message-meta";
        const author = document.createElement("strong");
        author.textContent = item.username;
        const time = document.createElement("time");
        time.textContent = item.created_at;
        meta.append(author, time);

        const body = document.createElement("p");
        body.textContent = item.message;
        article.append(meta, body);
        messages.append(article);
        messages.scrollTop = messages.scrollHeight;
    };

    if (typeof io === "undefined") {
        setStatus("無法載入連線元件", "offline");
        showError("即時客服元件載入失敗，請重新整理頁面。 ");
        return;
    }

    const socket = io();

    socket.on("connect", () => setStatus("已連線", "online"));
    socket.on("disconnect", () => setStatus("連線中斷，正在重試…", "offline"));
    socket.on("connect_error", () => setStatus("連線失敗", "offline"));
    socket.on("new_message", appendMessage);
    socket.on("chat_error", (data) => showError(data.message));

    form.addEventListener("submit", (event) => {
        event.preventDefault();
        const message = input.value.trim();
        if (!message || !socket.connected) return;

        errorBox.hidden = true;
        socket.emit("send_message", {message});
        input.value = "";
        counter.textContent = "0 / 500";
        input.focus();
    });

    input.addEventListener("input", () => {
        counter.textContent = `${input.value.length} / 500`;
    });

    input.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            form.requestSubmit();
        }
    });

    messages.scrollTop = messages.scrollHeight;
});
