import json
from types import SimpleNamespace

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import agent_service, models, tools

from app.database import Base


# =========================================================
# 1. 每个测试使用独立的内存数据库
# =========================================================

@pytest.fixture
def test_db(monkeypatch):

    test_engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False
        },
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False
    )

    Base.metadata.create_all(
        bind=test_engine
    )

    # tools.py 原本使用正式的 SessionLocal
    # 测试时替换成测试数据库
    monkeypatch.setattr(
        tools,
        "SessionLocal",
        TestingSessionLocal
    )

    # 每个测试开始前清空 Agent 会话
    agent_service.sessions.clear()

    yield TestingSessionLocal

    # 测试结束后清理
    agent_service.sessions.clear()

    Base.metadata.drop_all(
        bind=test_engine
    )


# =========================================================
# 2. 创建测试工单的辅助函数
# =========================================================

def create_test_ticket(
    SessionLocal,
    title="pytest删除测试",
    priority="normal"
):
    db = SessionLocal()

    try:
        ticket = models.Ticket(
            title=title,
            priority=priority,
            status="pending"
        )

        db.add(ticket)
        db.commit()
        db.refresh(ticket)

        return ticket.id

    finally:
        db.close()


# =========================================================
# 3. 判断工单是否存在
# =========================================================

def ticket_exists(
    SessionLocal,
    ticket_id
):
    db = SessionLocal()

    try:
        ticket = db.get(
            models.Ticket,
            ticket_id
        )

        return ticket is not None

    finally:
        db.close()


# =========================================================
# 4. 模拟 LLM 返回删除 Tool Call
# =========================================================

def mock_delete_llm(
    monkeypatch,
    ticket_id
):

    tool_call = SimpleNamespace(
        id="test_delete_call",
        function=SimpleNamespace(
            name="request_delete_ticket",
            arguments=json.dumps(
                {
                    "ticket_id": ticket_id
                }
            )
        )
    )

    response_message = SimpleNamespace(
        tool_calls=[
            tool_call
        ],
        content=None
    )

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=response_message
            )
        ]
    )

    def fake_create(*args, **kwargs):
        return fake_response

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=fake_create
            )
        )
    )

    monkeypatch.setattr(
        agent_service,
        "client",
        fake_client
    )


# =========================================================
# 5. 测试：用户提出删除后不能立即删除
# =========================================================

def test_delete_request_does_not_delete_immediately(
    test_db,
    monkeypatch
):
    ticket_id = create_test_ticket(
        test_db
    )

    mock_delete_llm(
        monkeypatch,
        ticket_id
    )

    reply = agent_service.run_agent(
        session_id="delete_test_1",
        message=f"删除{ticket_id}号工单"
    )

    # 应该要求确认
    assert "确认删除" in reply

    # 工单此时必须还存在
    assert ticket_exists(
        test_db,
        ticket_id
    )

    # Agent 应该保存待确认状态
    session = agent_service.sessions[
        "delete_test_1"
    ]

    assert (
        session["pending_action"]["type"]
        == "delete_ticket"
    )

    assert (
        session["pending_action"]["ticket_id"]
        == ticket_id
    )


# =========================================================
# 6. 测试：确认后才真正删除
# =========================================================

def test_delete_after_confirmation(
    test_db
):
    ticket_id = create_test_ticket(
        test_db
    )

    session_id = "delete_test_2"

    # 模拟前一轮已经进入等待确认状态
    session = agent_service.get_session(
        session_id
    )

    session["pending_action"] = {
        "type": "delete_ticket",
        "ticket_id": ticket_id
    }

    reply = agent_service.run_agent(
        session_id=session_id,
        message="确认"
    )

    # 工单应该真正被删除
    assert not ticket_exists(
        test_db,
        ticket_id
    )

    assert "成功删除" in reply

    # pending_action 应该被清空
    assert (
        session["pending_action"]["type"]
        is None
    )

    assert (
        session["pending_action"]["ticket_id"]
        is None
    )


# =========================================================
# 7. 测试：取消后不能删除
# =========================================================

def test_cancel_delete_keeps_ticket(
    test_db
):
    ticket_id = create_test_ticket(
        test_db
    )

    session_id = "delete_test_3"

    session = agent_service.get_session(
        session_id
    )

    session["pending_action"] = {
        "type": "delete_ticket",
        "ticket_id": ticket_id
    }

    reply = agent_service.run_agent(
        session_id=session_id,
        message="取消"
    )

    # 工单应该仍然存在
    assert ticket_exists(
        test_db,
        ticket_id
    )

    assert "取消" in reply

    # pending_action 应该清空
    assert (
        session["pending_action"]["type"]
        is None
    )

    assert (
        session["pending_action"]["ticket_id"]
        is None
    )

def mock_normal_llm(monkeypatch):
    response_message = SimpleNamespace(
        tool_calls=None,
        content="当前没有需要确认的操作。"
    )

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=response_message
            )
        ]
    )

    def fake_create(*args, **kwargs):
        return fake_response

    fake_client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=fake_create
            )
        )
    )

    monkeypatch.setattr(
        agent_service,
        "client",
        fake_client
    )

def test_delete_confirmation_is_isolated_between_sessions(
    test_db,
    monkeypatch
):
    ticket_id = create_test_ticket(
        test_db
    )

    mock_normal_llm(monkeypatch)

    # user001 有一个等待确认的删除操作
    session_a = agent_service.get_session(
        "user001"
    )

    session_a["pending_action"] = {
        "type": "delete_ticket",
        "ticket_id": ticket_id
    }

    # user002 是完全独立的会话
    session_b = agent_service.get_session(
        "user002"
    )

    assert (
        session_b["pending_action"]["type"]
        is None
    )

    # user002 回复确认
    agent_service.run_agent(
        session_id="user002",
        message="确认"
    )

    # user002 不能删除 user001 等待确认的工单
    assert ticket_exists(
        test_db,
        ticket_id
    )

    # user001 的待确认状态也必须继续存在
    assert (
        session_a["pending_action"]["type"]
        == "delete_ticket"
    )

    assert (
        session_a["pending_action"]["ticket_id"]
        == ticket_id
    )
