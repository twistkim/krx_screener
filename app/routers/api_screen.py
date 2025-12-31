from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func

from app.core.db import get_db
from app.models.screen_result import ScreenResult
from app.models.screen_run import ScreenRun
from app.models.symbol import Symbol
from app.services.krx_service import resolve_asof_date
from app.services.screener_service import run_screener

router = APIRouter()


@router.post("/admin/run-screen")
async def admin_run_screen(
    market: str = "ALL",
    asof: str | None = None,  # "YYYYMMDD"
    top_n: int = 50,
    db: AsyncSession = Depends(get_db),
):
    asof_yyyymmdd = asof or resolve_asof_date()
    asof_date = datetime.strptime(asof_yyyymmdd, "%Y%m%d").date()
    return await run_screener(db, asof_date=asof_date, market=market, top_n=top_n)


@router.get("/reco")
async def get_reco(
    run_id: int,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    q = (
        select(
            ScreenResult.symbol,
            Symbol.name,
            ScreenResult.score,
            ScreenResult.tags,
            ScreenResult.explain,
        )
        .select_from(ScreenResult)
        .outerjoin(Symbol, Symbol.symbol == ScreenResult.symbol)
        .where(ScreenResult.run_id == run_id)
        .order_by(desc(ScreenResult.score))
        .limit(limit)
    )

    rows = (await db.execute(q)).all()
    items = [
        {"symbol": r[0], "name": r[1] or "", "score": float(r[2]), "tags": r[3], "explain": r[4]}
        for r in rows
    ]
    return {"ok": True, "run_id": run_id, "items": items}


@router.get("/reco/latest")
async def get_reco_latest(
    market: str = "ALL",
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    run_id = (
        await db.execute(
            select(func.max(ScreenRun.id)).where(ScreenRun.market == market)
        )
    ).scalar()

    if not run_id:
        raise HTTPException(status_code=404, detail="No screen run found. Run /api/admin/run-screen first.")

    return await get_reco(run_id=int(run_id), limit=limit, db=db)