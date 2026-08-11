import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from database import Base, get_db


# =========================================================
# 1. 每个测试创建独立的测试环境
# =========================================================

@pytest.fixture
def client():

    # 创建本次测试专用的内存 SQLite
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

    # 创建数据库表
    Base.metadata.create_all(
        bind=test_engine
    )

    # 替换正式数据库依赖
    def override_get_db():
        db = TestingSessionLocal()

        try:
            yield db

        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    # 创建测试客户端
    with TestClient(app) as test_client:
        yield test_client

    # =====================================================
    # 测试结束后的清理工作
    # =====================================================

    app.dependency_overrides.clear()

    Base.metadata.drop_all(
        bind=test_engine
    )

    test_engine.dispose()


# =========================================================
# 2. 测试创建工单
# =========================================================

def test_create_ticket(client):
    response = client.post(
        "/tickets",
        json={
            "title": "pytest网络故障",
            "priority": "high"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["title"] == "pytest网络故障"
    assert data["priority"] == "high"
    assert data["status"] == "pending"
    assert "id" in data


# =========================================================
# 3. 测试查询工单
# =========================================================

def test_get_ticket(client):
    create_response = client.post(
        "/tickets",
        json={
            "title": "pytest打印机故障",
            "priority": "normal"
        }
    )

    assert create_response.status_code == 200

    ticket_id = create_response.json()["id"]

    response = client.get(
        f"/tickets/{ticket_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == ticket_id
    assert data["title"] == "pytest打印机故障"
    assert data["priority"] == "normal"


# =========================================================
# 4. 测试 PATCH 部分更新
# =========================================================

def test_patch_ticket(client):
    create_response = client.post(
        "/tickets",
        json={
            "title": "pytest电脑故障",
            "priority": "low"
        }
    )

    assert create_response.status_code == 200

    ticket = create_response.json()
    ticket_id = ticket["id"]

    response = client.patch(
        f"/tickets/{ticket_id}",
        json={
            "status": "completed"
        }
    )

    assert response.status_code == 200

    data = response.json()

    # status 修改成功
    assert data["status"] == "completed"

    # 没有传入的字段必须保持原值
    assert data["title"] == "pytest电脑故障"
    assert data["priority"] == "low"