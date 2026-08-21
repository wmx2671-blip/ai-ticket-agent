from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    title: Mapped[str] = mapped_column(
        String(200)
    )

    priority: Mapped[str] = mapped_column(
        String(20),
        default="normal"
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending"
    )
