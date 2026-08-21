from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from typing import Literal
import logging
from pathlib import Path
import groq

from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import models
from app.agent_service import run_agent
from app.database import Base, engine, get_db

logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)

app = FastAPI()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "static"

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

class ChatRequest(BaseModel):
    session_id: str
    message: str

class TicketUpdate(BaseModel):
    title: str | None = None

    priority: Literal[
        "low",
        "normal",
        "high"
    ] | None = None

    status: Literal[
        "pending",
        "processing",
        "completed"
    ] | None = None

class TicketCreate(BaseModel):
    title: str
    priority: Literal["low", "normal", "high"]


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/tickets")
def create_ticket(
    ticket: TicketCreate,
    db: Session = Depends(get_db)
):
    new_ticket = models.Ticket(
        title=ticket.title,
        priority=ticket.priority,
        status="pending"
    )

    db.add(new_ticket)

    db.commit()

    db.refresh(new_ticket)

    return new_ticket


@app.get("/tickets/{ticket_id}")
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db)
):
    ticket = db.get(models.Ticket, ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    return ticket

@app.get("/tickets")
def get_tickets(
    db: Session = Depends(get_db)
):
    tickets = db.query(models.Ticket).all()

    return tickets

@app.patch("/tickets/{ticket_id}")
def update_ticket(
    ticket_id: int,
    ticket: TicketUpdate,
    db: Session = Depends(get_db)
):
    db_ticket = db.get(models.Ticket, ticket_id)

    if db_ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    if ticket.title is not None:
        db_ticket.title = ticket.title

    if ticket.priority is not None:
        db_ticket.priority = ticket.priority

    if ticket.status is not None:
        db_ticket.status = ticket.status

    db.commit()
    db.refresh(db_ticket)

    return db_ticket

@app.delete("/tickets/{ticket_id}")
def delete_ticket(
    ticket_id: int,
    db: Session = Depends(get_db)
):
    ticket = db.get(models.Ticket, ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    db.delete(ticket)

    db.commit()

    return {
        "message": "Ticket deleted successfully"
    }

@app.post("/chat")
def chat(request: ChatRequest):
    try:
        reply = run_agent(
            session_id=request.session_id,
            message=request.message
        )

        return {
            "session_id": request.session_id,
            "reply": reply
        }

    except groq.RateLimitError:
        raise HTTPException(
            status_code=503,
            detail="AI 服务请求过于频繁，请稍后重试"
        )

    except groq.APITimeoutError:
        raise HTTPException(
            status_code=504,
            detail="AI 服务响应超时，请稍后重试"
        )

    except groq.APIConnectionError:
        raise HTTPException(
            status_code=503,
            detail="暂时无法连接 AI 服务，请稍后重试"
        )

    except groq.APIStatusError:
        logger.exception("Groq API request failed")

        raise HTTPException(
            status_code=502,
            detail="AI 服务请求失败，请稍后重试"
        )

    except (ValueError, KeyError, TypeError):
        logger.exception("Agent tool arguments error")

        raise HTTPException(
            status_code=502,
            detail="AI 返回的工具参数格式异常，请重新尝试"
        )

    except Exception:
        logger.exception("Unexpected chat error")

        raise HTTPException(
            status_code=500,
            detail="服务器内部错误"
        )
