from application.session import ChatSession
from ui.gui_ui import ChatGUI


def main() -> None:
    ui = ChatGUI()
    session = ChatSession(ui, port=8080, user_name="User")
    ui.bind(session)
    ui.mainloop()


if __name__ == "__main__":
    main()
