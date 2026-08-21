from app.database import SessionLocal
from app import models
from app.rag_service import search_knowledge_base


def get_ticket_tool(ticket_id: int):
    db = SessionLocal()

    try:
        ticket = db.get(models.Ticket, ticket_id)

        if ticket is None:
            return {
                "success": False,
                "message": "Ticket not found"
            }

        return {
            "success": True,
            "ticket": {
                "id": ticket.id,
                "title": ticket.title,
                "priority": ticket.priority,
                "status": ticket.status
            }
        }

    finally:
        db.close()

def create_ticket_tool(title: str, priority: str):
    db = SessionLocal()

    try:
        new_ticket = models.Ticket(
            title=title,
            priority=priority,
            status="pending"
        )

        db.add(new_ticket)
        db.commit()
        db.refresh(new_ticket)

        return {
            "success": True,
            "ticket": {
                "id": new_ticket.id,
                "title": new_ticket.title,
                "priority": new_ticket.priority,
                "status": new_ticket.status
            }
        }

    finally:
        db.close()


def list_tickets_tool():
    db = SessionLocal()

    try:
        tickets = db.query(models.Ticket).all()

        return {
            "success": True,
            "tickets": [
                {
                    "id": ticket.id,
                    "title": ticket.title,
                    "priority": ticket.priority,
                    "status": ticket.status
                }
                for ticket in tickets
            ]
        }

    finally:
        db.close()

def update_ticket_tool(
    ticket_id: int,
    title: str | None = None,
    priority: str | None = None,
    status: str | None = None
):
    db = SessionLocal()

    try:
        ticket = db.get(models.Ticket, ticket_id)

        if ticket is None:
            return {
                "success": False,
                "message": "Ticket not found"
            }

        if title is not None:
            ticket.title = title

        if priority is not None:
            ticket.priority = priority

        if status is not None:
            ticket.status = status

        db.commit()
        db.refresh(ticket)

        return {
            "success": True,
            "ticket": {
                "id": ticket.id,
                "title": ticket.title,
                "priority": ticket.priority,
                "status": ticket.status
            }
        }

    finally:
        db.close()

def delete_ticket_tool(ticket_id: int):
    db = SessionLocal()

    try:
        ticket = db.get(models.Ticket, ticket_id)

        if ticket is None:
            return {
                "success": False,
                "message": "Ticket not found"
            }

        db.delete(ticket)
        db.commit()

        return {
            "success": True,
            "message": "Ticket deleted successfully"
        }

    finally:
        db.close()
def search_tickets_tool(keyword: str):
    db = SessionLocal()

    try:
        tickets = (
            db.query(models.Ticket)
            .filter(models.Ticket.title.contains(keyword))
            .all()
        )

        return {
            "success": True,
            "tickets": [
                {
                    "id": ticket.id,
                    "title": ticket.title,
                    "priority": ticket.priority,
                    "status": ticket.status
                }
                for ticket in tickets
            ]
        }

    finally:
        db.close()


def search_knowledge_base_tool(query: str, top_k: int = 3):
    results = search_knowledge_base(query, top_k=top_k)

    return {
        "success": True,
        "results": results,
        "message": (
            "Knowledge base is empty or no relevant content was found."
            if not results else ""
        )
    }
