"""SQLAlchemy models for the todos service."""

import enum
import uuid
from datetime import date

from sqlalchemy import Enum, Uuid, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Priority(enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class Todo(Base):
    __tablename__ = "todos"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(), primary_key=True, server_default=text("gen_random_uuid()")
    )
    # Plain uuid column, no foreign key: sections live in a different database.
    section_id: Mapped[uuid.UUID] = mapped_column(Uuid(), nullable=False)
    title: Mapped[str]
    priority: Mapped[Priority] = mapped_column(
        Enum(Priority, name="priority", values_callable=lambda p: [m.name for m in p]),
        nullable=False,
        server_default=text("'LOW'"),
    )
    due_date: Mapped[date | None]
    completed: Mapped[bool] = mapped_column(default=False)
    order: Mapped[int]
