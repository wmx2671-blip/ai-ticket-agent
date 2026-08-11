import agent_service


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