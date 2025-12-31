from datetime import datetime, date
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Date, DateTime, Integer, String

from app.core.db import Base


class ScreenRun(Base):
    __tablename__ = "screen_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asof_date: Mapped[date] = mapped_column(Date, index=True)
    market: Mapped[str] = mapped_column(String(20), default="ALL", index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)