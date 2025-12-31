from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import Float, ForeignKey, Integer, String, JSON

from app.core.db import Base


class ScreenResult(Base):
    __tablename__ = "screen_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    run_id: Mapped[int] = mapped_column(ForeignKey("screen_runs.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(12), index=True)

    score: Mapped[float] = mapped_column(Float, index=True)
    tags: Mapped[list[str]] = mapped_column(JSON)     # ["SIDEWAYS", "OBV_UP", ...]
    explain: Mapped[dict] = mapped_column(JSON)       # {"range_pct":..., "vol_ratio":...}