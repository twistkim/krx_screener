from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Literal

from pykrx import stock
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.krx_ingest_service import upsert_daily_bars, upsert_symbols

Market = Literal["ALL", "KOSPI", "KOSDAQ", "KONEX"]


def _parse_yyyymmdd(s: str) -> date:
    return datetime.strptime(s, "%Y%m%d").date()


def _fmt_yyyymmdd(d: date) -> str:
    return d.strftime("%Y%m%d")


async def backfill_daily_bars(
    db: AsyncSession,
    market: Market,
    end_yyyymmdd: str,
    days: int = 180,
    upsert_symbol_master: bool = True,
) -> dict:
    """
    end_yyyymmdd 기준으로 과거 days(캘린더 기준) 범위를 돌며
    해당 날짜의 전종목 OHLCV를 가져와 DB에 upsert.
    - 주말/공휴일(비거래일)은 아예 스킵(영업일만 적재)
    - 영업일인데도 데이터가 0건이면 스킵
    """
    end_d = _parse_yyyymmdd(end_yyyymmdd)
    start_d = end_d - timedelta(days=days)

    # symbols는 end 날짜 기준으로 1회만 업데이트(선택)
    if upsert_symbol_master:
        await upsert_symbols(db, end_yyyymmdd, market=market)

    total_saved = 0
    fetched_days = 0
    skipped_days = 0
    attempted_business_days = 0

    cur = start_d
    while cur <= end_d:
        ymd = _fmt_yyyymmdd(cur)

        # 주말/휴일이면 "이전 영업일"로 보정되거나 데이터가 나올 수 있으니
        # 아예 '영업일'만 통과시키자.
        biz = stock.get_nearest_business_day_in_a_week(ymd, prev=True)
        if biz != ymd:
            skipped_days += 1
            cur += timedelta(days=1)
            continue

        attempted_business_days += 1
        n = await upsert_daily_bars(db, ymd, market=market)
        if n > 0:
            total_saved += n
            fetched_days += 1
        else:
            skipped_days += 1

        cur += timedelta(days=1)

    return {
        "ok": True,
        "market": market,
        "start": _fmt_yyyymmdd(start_d),
        "end": end_yyyymmdd,
        "days_requested": days,
        "calendar_days_total": (end_d - start_d).days + 1,
        "business_days_attempted": attempted_business_days,
        "trading_days_fetched": fetched_days,
        "calendar_days_skipped": skipped_days,
        "rows_upserted_total": total_saved,
    }