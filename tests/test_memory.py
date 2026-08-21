from types import SimpleNamespace

from app import agent_service


def test_trim_conversation_history():
    history = [
        {
            "role": "system",
            "content": "system prompt"
        }
    ]

    # 人为制造 15 轮对话
    for i in range(15):
        history.append(
            {
                "role": "user",
                "content": f"user message {i}"
            }
        )

        history.append(
            {
                "role": "assistant",
                "content": f"assistant message {i}"
            }
        )

    # 执行裁剪
    agent_service.trim_conversation_history(
        history
    )

    # system prompt 必须保留
    assert history[0]["role"] == "system"

    # 只应该剩最近 10 个 user
    user_messages = [
        message
        for message in history
        if message["role"] == "user"
    ]

    assert len(user_messages) == 10

    # 最旧的应该从第 5 轮开始
    assert user_messages[0]["content"] == "user message 5"

    # 最新的一轮必须还在
    assert user_messages[-1]["content"] == "user message 14"


def test_serialize_assistant_tool_message_returns_dict():
    response_message = SimpleNamespace(
        content=None,
        tool_calls=[
            SimpleNamespace(
                id="call-1",
                function=SimpleNamespace(
                    name="list_tickets",
                    arguments="{}"
                )
            )
        ]
    )

    message = agent_service.serialize_assistant_tool_message(
        response_message
    )

    assert message == {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call-1",
                "type": "function",
                "function": {
                    "name": "list_tickets",
                    "arguments": "{}"
                }
            }
        ]
    }


def test_tool_call_history_can_be_reused_on_next_turn(monkeypatch):
    tool_call = SimpleNamespace(
        id="call-list",
        function=SimpleNamespace(
            name="list_tickets",
            arguments="{}"
        )
    )

    responses = iter([
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=None,
                        tool_calls=[tool_call]
                    )
                )
            ]
        ),
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="查询完成",
                        tool_calls=None
                    )
                )
            ]
        ),
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="可以继续对话",
                        tool_calls=None
                    )
                )
            ]
        )
    ])

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: next(responses)
            )
        )
    )

    monkeypatch.setattr(agent_service, "client", fake_client)
    monkeypatch.setitem(
        agent_service.TOOL_HANDLERS,
        "list_tickets",
        lambda: {"success": True, "tickets": []}
    )
    agent_service.sessions.clear()

    first_reply = agent_service.run_agent(
        "tool-history-test",
        "查询所有工单"
    )
    second_reply = agent_service.run_agent(
        "tool-history-test",
        "继续"
    )

    history = agent_service.sessions[
        "tool-history-test"
    ]["conversation_history"]

    assert first_reply == "查询完成"
    assert second_reply == "可以继续对话"
    assert all(isinstance(message, dict) for message in history)

    agent_service.sessions.clear()
