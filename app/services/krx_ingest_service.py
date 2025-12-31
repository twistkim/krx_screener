from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandas as pd
from pykrx import stock
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.symbol import Symbol
from app.models.daily_bar import DailyBar


Market = Literal["ALL", "KOSPI", "KOSDAQ", "KONEX"]


def _df_to_daily_rows(df: pd.DataFrame, asof_yyyymmdd: str) -> list[dict]:
    # pykrx df: index=ticker, columns: 시가/고가/저가/종가/거래량 ...(거래대금 등은 있을 수도)
    d = datetime.strptime(asof_yyyymmdd, "%Y%m%d").date()

    df2 = df.copy()
    df2 = df2.reset_index()  # ticker 컬럼 만들기
    # 컬럼명이 한글일 수 있으니 안전하게 처리
    # (시가/고가/저가/종가/거래량) 키를 우선 사용
    rows = []
    for _, r in df2.iterrows():
        ticker = str(r[df2.columns[0]])  # 첫 컬럼이 티커(또는 티커명)인 케이스를 방지
        # reset_index 후 첫 컬럼이 '티커' 또는 'index'가 되는 경우가 많음
        # 가장 확실: 컬럼명에 '티커'가 있으면 그걸 사용
        if "티커" in df2.columns:
            ticker = str(r["티커"])
        elif "index" in df2.columns:
            ticker = str(r["index"])

        rows.append(
            {
                "symbol": ticker,
                "d": d,
                "open": int(r.get("시가", 0)),
                "high": int(r.get("고가", 0)),
                "low": int(r.get("저가", 0)),
                "close": int(r.get("종가", 0)),
                "volume": int(r.get("거래량", 0)),
            }
        )
    return rows


async def upsert_symbols(db: AsyncSession, asof_yyyymmdd: str, market: Market) -> int:
    tickers = stock.get_market_ticker_list(asof_yyyymmdd, market=market)
    if not tickers:
        return 0

    payload = []
    for t in tickers:
        # name 조회는 ticker당 1회라 하루 1회면 충분히 감당 가능
        payload.append({"symbol": t, "name": stock.get_market_ticker_name(t), "market": market})

    stmt = insert(Symbol).values(payload)
    stmt = stmt.on_duplicate_key_update(
        name=stmt.inserted.name,
        market=stmt.inserted.market,
        updated_at=datetime.utcnow(),
    )
    await db.execute(stmt)
    await db.commit()
    return len(payload)


async def upsert_daily_bars(db: AsyncSession, asof_yyyymmdd: str, market: Market) -> int:
    df = stock.get_market_ohlcv_by_ticker(asof_yyyymmdd, market=market)

    if df is None or df.empty:
        return 0

    # ✅ 공휴일/비거래일 방어: 종가/거래량이 전부 0이면 스킵
    if (
        ("종가" in df.columns and df["종가"].fillna(0).max() == 0)
        and ("거래량" in df.columns and df["거래량"].fillna(0).max() == 0)
    ):
        return 0

    rows = _df_to_daily_rows(df, asof_yyyymmdd)

    stmt = insert(DailyBar).values(rows)
    stmt = stmt.on_duplicate_key_update(
        open=stmt.inserted.open,
        high=stmt.inserted.high,
        low=stmt.inserted.low,
        close=stmt.inserted.close,
        volume=stmt.inserted.volume,
    )
    await db.execute(stmt)
    await db.commit()
    return len(rows)