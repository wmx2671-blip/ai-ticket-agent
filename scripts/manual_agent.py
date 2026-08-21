from app.agent_service import run_agent

session_id = "terminal_user"

while True:
    message = input("你：")

    if message in ["退出", "exit", "quit"]:
        break

    result = run_agent(
        session_id=session_id,
        message=message
    )

    print("Agent：", result)
