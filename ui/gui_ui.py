import tkinter as tk
from tkinter import ttk

from application.i_model_subscriber import IModelSubscriber
from application.message_view import MessageView
from application.session import ChatSession


class ChatGUI(tk.Tk, IModelSubscriber):
    def __init__(self) -> None:
        super().__init__()
        self._session: ChatSession | None = None
        self._last_count = 0
        self.title("Сетевой чат (GUI)")
        self.geometry("600x450")

        self._build_ui()
        self._poll_id = None
        self._start_polling()

    def bind(self, session: ChatSession) -> None:
        self._session = session

    # ---------- UI ----------
    def _build_ui(self) -> None:
        # top bar: name + role
        top = ttk.Frame(self, padding=6)
        top.pack(fill=tk.X)

        ttk.Label(top, text="Имя:").pack(side=tk.LEFT)
        self._name_var = tk.StringVar(value="User")
        self._name_entry = ttk.Entry(top, textvariable=self._name_var, width=15)
        self._name_entry.pack(side=tk.LEFT, padx=(4, 8))
        ttk.Button(top, text="Задать", command=self._on_set_name).pack(side=tk.LEFT)

        ttk.Separator(top, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=8)

        self._server_btn = ttk.Button(top, text="Запустить сервер", command=self._on_server)
        self._server_btn.pack(side=tk.LEFT)
        self._connect_btn = ttk.Button(top, text="Подключить клиент", command=self._on_connect)
        self._connect_btn.pack(side=tk.LEFT, padx=(4, 0))

        # chat controls
        mid = ttk.Frame(self, padding=6)
        mid.pack(fill=tk.X)
        ttk.Label(mid, text="Чат:").pack(side=tk.LEFT)
        self._chat_var = tk.StringVar()
        self._chat_entry = ttk.Entry(mid, textvariable=self._chat_var, width=10)
        self._chat_entry.pack(side=tk.LEFT, padx=(4, 8))
        ttk.Button(mid, text="Создать", command=self._on_create).pack(side=tk.LEFT)
        ttk.Button(mid, text="Открыть", command=self._on_open).pack(side=tk.LEFT, padx=(4, 0))

        # messages area
        self._messages = tk.Listbox(self, height=18)
        self._messages.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # input
        bottom = ttk.Frame(self, padding=6)
        bottom.pack(fill=tk.X)
        self._text_var = tk.StringVar()
        self._input = ttk.Entry(bottom, textvariable=self._text_var)
        self._input.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._input.bind("<Return>", lambda _e: self._on_send())
        ttk.Button(bottom, text="Отправить", command=self._on_send).pack(side=tk.LEFT, padx=(6, 0))

        self._status = tk.StringVar(value="готово")
        ttk.Label(self, textvariable=self._status, anchor=tk.W, padding=(6, 2)).pack(fill=tk.X)

    # ---------- IModelSubscriber ----------
    def on_client_connected(self) -> None:
        self._set_status("клиент подключён")

    def show_chat_ids(self, chat_ids: list[int]) -> None:
        pass

    def show_chat(self, id: int, ip: int, port: int) -> None:
        self._set_status(f"чат {id} открыт (ip={ip}, port={port})")
        self._refresh_messages()

    def show_messages(self, messages: list[MessageView]) -> None:
        for message in messages:
            self._append_message(message)

    # ---------- actions ----------
    def _on_set_name(self) -> None:
        name = self._name_var.get().strip()
        if not name:
            return
        self._session.set_user_name(name)
        self._set_status(f"имя установлено: {name}")

    def _on_server(self) -> None:
        try:
            self._session.start_server()
            self._set_status("сервер запущен")
        except RuntimeError as exc:
            self._set_status(f"ошибка сервера: {exc}")

    def _on_connect(self) -> None:
        try:
            self._session.connect_client()
            self._set_status("клиент подключён")
        except RuntimeError as exc:
            self._set_status(f"ошибка подключения: {exc}")

    def _on_create(self) -> None:
        try:
            chat_id = self._session.create_chat()
            self._chat_var.set(str(chat_id))
            self._set_status(f"чат создан: {chat_id}")
        except RuntimeError as exc:
            self._set_status(f"ошибка создания чата: {exc}")

    def _on_open(self) -> None:
        try:
            chat_id = int(self._chat_var.get().strip())
        except ValueError:
            self._set_status("укажите числовой id чата")
            return
        self._session.show_chat(chat_id)

    def _on_send(self) -> None:
        text = self._text_var.get().strip()
        if not text:
            return
        self._text_var.set("")
        try:
            self._session.send_message(text)
        except RuntimeError as exc:
            self._set_status(f"ошибка отправки: {exc}")

    # ---------- messages ----------
    def _append_message(self, message: MessageView) -> None:
        when = message.date.strftime("%H:%M:%S") if message.date else "--:--:--"
        self._messages.insert(tk.END, f"[{when}] {message.sender}: {message.text}")
        self._messages.see(tk.END)

    def _refresh_messages(self) -> None:
        if self._session is None:
            return
        chat = self._session.active_chat
        if chat is None:
            return
        count = len(chat.messages)
        if count > self._last_count:
            new_messages = chat.messages[self._last_count:]
            self._last_count = count
            views = [
                MessageView(text=m.text or "", date=m.date, sender=m.sender_name or "неизвестно")
                for m in new_messages
            ]
            self.show_messages(views)

    def _start_polling(self) -> None:
        self._last_count = 0
        self._poll()

    def _poll(self) -> None:
        self._refresh_messages()
        self._poll_id = self.after(500, self._poll)

    def _set_status(self, text: str) -> None:
        self._status.set(text)


def run_gui(session: ChatSession) -> None:
    app = ChatGUI()
    app.bind(session)
    app.mainloop()
