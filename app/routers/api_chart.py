from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.models.daily_bar import DailyBar
from app.models.symbol import Symbol

router = APIRouter()


def _calc_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    diff = close.diff()
    direction = diff.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
    return (direction.fillna(0) * volume).cumsum()


@router.get("/chart/{symbol}")
async def get_chart(
    symbol: str,
    limit: int = 200,          # 최근 N 거래일
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    # 종목명
    name = (
        await db.execute(select(Symbol.name).where(Symbol.symbol == symbol))
    ).scalar()
    name = name or ""

    # 최근 limit개 일봉(내림차순으로 뽑고, 프론트용으로 다시 오름차순)
    rows = (await db.execute(
        select(
            DailyBar.d, DailyBar.open, DailyBar.high, DailyBar.low, DailyBar.close, DailyBar.volume
        )
        .where(DailyBar.symbol == symbol)
        .order_by(desc(DailyBar.d))
        .limit(limit)
    )).all()

    if not rows:
        raise HTTPException(status_code=404, detail="No daily bars for this symbol.")

    df = pd.DataFrame(rows, columns=["d", "open", "high", "low", "close", "volume"])
    df = df.sort_values("d")

    # 0값(비거래일 찌꺼기) 방어
    df = df[(df["close"] > 0) & (df["volume"] >= 0)]

    df["ma20"] = df["close"].rolling(20).mean()
    df["ma60"] = df["close"].rolling(60).mean()
    df["vol_ma20"] = df["volume"].rolling(20).mean()
    df["obv"] = _calc_obv(df["close"], df["volume"])

    def to_list(s):
        # NaN은 None으로
        out = []
        for v in s.tolist():
            if pd.isna(v):
                out.append(None)
            else:
                out.append(float(v))
        return out

    return {
        "ok": True,
        "symbol": symbol,
        "name": name,
        "dates": [d.isoformat() for d in df["d"]],
        "open": to_list(df["open"]),
        "high": to_list(df["high"]),
        "low": to_list(df["low"]),
        "close": to_list(df["close"]),
        "volume": to_list(df["volume"]),
        "ma20": to_list(df["ma20"]),
        "ma60": to_list(df["ma60"]),
        "vol_ma20": to_list(df["vol_ma20"]),
        "obv": to_list(df["obv"]),
    }