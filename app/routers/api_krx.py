from fastapi import APIRouter
from app.core.db import db_ping
from app.services.krx_service import (
    resolve_asof_date,
    fetch_ohlcv_by_ticker,
)

router = APIRouter()


@router.get("/health")
async def health():
    return {"ok": True, "db_ok": await db_ping()}


@router.get("/krx/asof-date")
async def krx_asof_date():
    return {"asof_date": resolve_asof_date()}


@router.get("/krx/ohlcv-preview")
async def krx_ohlcv_preview(market: str = "ALL", limit: int = 30):
    """
    전영업일 기준, 전종목 OHLCV를 받아서 상위 N개만 JSON으로 미리보기.
    (DB 저장은 다음 단계에서 붙임)
    """
    asof = resolve_asof_date()
    rows = fetch_ohlcv_by_ticker(asof, market=market, limit=limit)
    return {"asof_date": asof, "market": market, "rows": rows}