import cmd

from application.i_model_subscriber import IModelSubscriber
from application.message_view import MessageView
from application.session import ChatSession


class ChatCLI(cmd.Cmd, IModelSubscriber):
    intro = "Добро пожаловать в сетевой чат (CLI). Введите help для списка команд.\n"
    prompt = "(chat) "

    def __init__(self) -> None:
        super().__init__()
        self._session: ChatSession | None = None
        self._last_message_count = 0

    def bind(self, session: ChatSession) -> None:
        self._session = session

    # ---------- IModelSubscriber ----------
    def on_client_connected(self) -> None:
        print("[система] клиент подключён")

    def show_chat_ids(self, chat_ids: list[int]) -> None:
        print("[чаты]", chat_ids)

    def show_chat(self, id: int, ip: int, port: int) -> None:
        print(f"[чат] выбран чат {id} (ip={ip}, port={port})")
        self._refresh_messages()

    def show_messages(self, messages: list[MessageView]) -> None:
        for message in messages:
            self._print_message(message)

    # ---------- helpers ----------
    def _print_message(self, message: MessageView) -> None:
        when = message.date.strftime("%H:%M:%S") if message.date else "--:--:--"
        print(f"[{when}] {message.sender}: {message.text}")

    def _refresh_messages(self) -> None:
        if self._session is None:
            return
        chat = self._session.active_chat
        if chat is None:
            return
        count = len(chat.messages)
        if count > self._last_message_count:
            new_messages = chat.messages[self._last_message_count:]
            self._last_message_count = count
            views = [
                MessageView(
                    text=m.text or "",
                    date=m.date,
                    sender=m.sender_name or "неизвестно",
                )
                for m in new_messages
            ]
            self.show_messages(views)

    # ---------- commands ----------
    def do_name(self, arg: str) -> None:
        "Задать своё имя: name <имя>"
        name = arg.strip()
        if not name:
            print("имя не может быть пустым")
            return
        self._session.set_user_name(name)
        print(f"имя установлено: {name}")

    def do_server(self, arg: str) -> None:
        "Запустить сервер: server"
        try:
            self._session.start_server()
            print("сервер запущен")
        except RuntimeError as exc:
            print(f"ошибка: {exc}")

    def do_connect(self, arg: str) -> None:
        "Подключиться как клиент: connect"
        try:
            self._session.connect_client()
            print("подключено")
        except RuntimeError as exc:
            print(f"ошибка: {exc}")

    def do_create(self, arg: str) -> None:
        "Создать чат: create"
        try:
            chat_id = self._session.create_chat()
            print(f"чат создан, id={chat_id}")
        except RuntimeError as exc:
            print(f"ошибка: {exc}")

    def do_chat(self, arg: str) -> None:
        "Выбрать чат: chat <id>"
        try:
            chat_id = int(arg.strip())
        except ValueError:
            print("укажите числовой id чата")
            return
        self._session.show_chat(chat_id)

    def do_send(self, arg: str) -> None:
        "Отправить сообщение: send <текст>"
        text = arg.strip()
        if not text:
            print("текст не может быть пустым")
            return
        try:
            self._session.send_message(text)
        except RuntimeError as exc:
            print(f"ошибка: {exc}")

    def do_show(self, arg: str) -> None:
        "Показать сообщения текущего чата: show"
        self._refresh_messages()

    def do_quit(self, arg: str) -> None:
        "Выйти: quit"
        print("выход")
        return True

    def do_exit(self, arg: str) -> None:
        return self.do_quit(arg)

    def postcmd(self, stop: bool, line: str) -> bool:
        self._refresh_messages()
        return stop

    def emptyline(self) -> None:
        pass


def run_cli(session: ChatSession) -> None:
    app = ChatCLI()
    app.bind(session)
    app.cmdloop()
