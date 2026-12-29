from application.session import ChatSession
from ui.cli_ui import ChatCLI


def main() -> None:
    ui = ChatCLI()
    session = ChatSession(ui, port=8080, user_name="User")
    ui.bind(session)
    ui.cmdloop()


if __name__ == "__main__":
    main()
