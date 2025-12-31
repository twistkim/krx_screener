from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.services.db_init_service import init_db
from app.services.krx_ingest_service import upsert_symbols, upsert_daily_bars
from app.services.krx_service import resolve_asof_date
from app.services.krx_backfill_service import backfill_daily_bars

router = APIRouter()


@router.post("/admin/init-db")
async def admin_init_db():
    await init_db()
    return {"ok": True}


@router.post("/admin/fetch-daily")
async def admin_fetch_daily(
    market: str = "ALL",
    asof: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """
    1) symbols upsert
    2) daily_bars upsert
    """
    asof_date = asof or resolve_asof_date()

    n_symbols = await upsert_symbols(db, asof_date, market=market)  # type: ignore
    n_bars = await upsert_daily_bars(db, asof_date, market=market)  # type: ignore

    return {
        "ok": True,
        "asof_date": asof_date,
        "market": market,
        "symbols_upserted": n_symbols,
        "daily_bars_upserted": n_bars,
    }

@router.post("/admin/backfill-daily")
async def admin_backfill_daily(
    market: str = "ALL",
    asof: str | None = None,     # "YYYYMMDD" (기본: 전영업일)
    days: int = 180,             # 기본 6개월
    db: AsyncSession = Depends(get_db),
):
    asof_date = asof or resolve_asof_date()
    return await backfill_daily_bars(db, market=market, end_yyyymmdd=asof_date, days=days)  # type: ignore