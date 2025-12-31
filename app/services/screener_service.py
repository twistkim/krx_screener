from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import select, desc, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.mysql import insert

from app.models.daily_bar import DailyBar
from app.models.screen_run import ScreenRun
from app.models.screen_result import ScreenResult


def _calc_obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    diff = close.diff()
    direction = diff.apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))
    return (direction.fillna(0) * volume).cumsum()


def _slope_simple(series: pd.Series) -> float:
    # 단순 기울기: (마지막-처음)/(길이-1)
    s = series.dropna()
    if len(s) < 2:
        return 0.0
    return float((s.iloc[-1] - s.iloc[0]) / (len(s) - 1))


async def run_screener(
    db: AsyncSession,
    asof_date,          # date
    market: str = "ALL",
    top_n: int = 50,
) -> dict[str, Any]:
    """
    1) 최근 120거래일 윈도우를 잡아 daily_bars 로드
    2) 종목별로 횡보 필터 → 스코어링
    3) screen_runs / screen_results 저장
    """
    # 최근 120 거래일 범위 잡기 (distinct dates)
    date_rows = await db.execute(
        select(DailyBar.d)
        .where(DailyBar.d <= asof_date)
        .distinct()
        .order_by(desc(DailyBar.d))
        .limit(120)
    )
    dates = [r[0] for r in date_rows.all()]
    if not dates:
        return {"ok": False, "reason": "no daily_bars found"}

    start_date = min(dates)

    rows = await db.execute(
        select(DailyBar.symbol, DailyBar.d, DailyBar.open, DailyBar.high, DailyBar.low, DailyBar.close, DailyBar.volume)
        .where(and_(DailyBar.d >= start_date, DailyBar.d <= asof_date))
    )
    data = rows.all()
    if not data:
        return {"ok": False, "reason": "no rows in range"}

    df = pd.DataFrame(data, columns=["symbol", "d", "open", "high", "low", "close", "volume"])
    df = df.sort_values(["symbol", "d"])

    results: list[dict] = []
    stats = {"symbols_total": 0, "enough_data": 0, "sideways": 0, "liquid": 0, "final": 0}

    # 파라미터(나중에 튜닝)
    N_SIDE = 20
    N_OBV = 20
    N_VOL = 20
    N_TREND = 60
    RANGE_PCT_MAX = 0.12       # 20일 박스폭 12% 이내면 횡보 후보(초기에는 넉넉히)
    TREND_MAX = 0.06           # 60일 MA 변화율 6% 이내면 추세 약함
    MIN_VOL_MA20 = 5_000       # 20일 평균 거래량 최소(너무 높으면 후보가 0이 됨)
    MIN_RANGE_PCT = 0.005      # 20일 박스폭 최소 0.5% (0%짜리 정지급 제거)

    for sym, g in df.groupby("symbol", sort=False):
        stats["symbols_total"] += 1
        if len(g) < max(N_SIDE, N_TREND, N_VOL) + 1:
            continue
        stats["enough_data"] += 1

        g = g.copy()

        # rolling
        g["sma60"] = g["close"].rolling(N_TREND).mean()
        g["vol_ma20"] = g["volume"].rolling(N_VOL).mean()
        g["obv"] = _calc_obv(g["close"], g["volume"])

        tail = g.tail(N_SIDE)
        last = g.iloc[-1]

        # 횡보(박스) 지표
        range_pct = float((tail["high"].max() - tail["low"].min()) / max(last["close"], 1))
        sma60_series = g["sma60"].dropna()
        trend_ratio = 0.0
        if len(sma60_series) >= 2:
            trend_ratio = float((sma60_series.iloc[-1] - sma60_series.iloc[0]) / max(sma60_series.iloc[0], 1))

        is_sideways = (range_pct <= RANGE_PCT_MAX) and (abs(trend_ratio) <= TREND_MAX)
        if not is_sideways:
            continue
        stats["sideways"] += 1

        # ✅ 유동성/정지급(0변동) 제거
        if float(last["volume"]) <= 0:
            continue

        vol_ma = float(last["vol_ma20"]) if pd.notna(last["vol_ma20"]) else 0.0
        if vol_ma < MIN_VOL_MA20:
            continue

        if range_pct < MIN_RANGE_PCT:
            continue
        stats["liquid"] += 1

        # 움직임 가능성 신호
        tags: list[str] = ["SIDEWAYS"]
        score = 0.0

        # OBV 기울기(최근 20일)
        obv_slope = _slope_simple(g["obv"].tail(N_OBV))
        if obv_slope > 0:
            score += 30
            tags.append("OBV_UP")

        # 거래량 스파이크(오늘/20MA)
        vol_ratio = float(last["volume"] / vol_ma) if vol_ma > 0 else 0.0
        if vol_ratio >= 1.5:
            score += 25
            tags.append("VOL_SPIKE")

        # 박스 상단(최근 20일 종가 최고) 돌파
        prev20 = g["close"].iloc[-(N_SIDE + 1):-1]
        breakout = float(last["close"]) > float(prev20.max())
        if breakout:
            score += 25
            tags.append("BREAKOUT")

        # 저점이 조금씩 높아지는(간단판) 체크: 최근 10일 최저가 > 그 이전 10일 최저가
        lows20 = g["low"].tail(20)
        if len(lows20) == 20 and float(lows20.iloc[10:].min()) > float(lows20.iloc[:10].min()):
            score += 20
            tags.append("HIGHER_LOW")

        if score > 100:
            score = 100.0

        explain = {
            "range_pct_20": round(range_pct, 4),
            "trend_ratio_60ma": round(trend_ratio, 4),
            "obv_slope_20": round(obv_slope, 4),
            "vol_ratio_20ma": round(vol_ratio, 4),
            "breakout_20": bool(breakout),
        }

        # ✅ 점수 0(시그널 없음)은 추천에서 제외
        if score <= 0:
            continue

        stats["final"] += 1
        results.append({"symbol": sym, "score": score, "tags": tags, "explain": explain})

    # 점수 상위 정렬
    results.sort(key=lambda x: x["score"], reverse=True)

    # run 저장
    run = ScreenRun(asof_date=asof_date, market=market)
    db.add(run)
    await db.commit()
    await db.refresh(run)

    # 결과 저장(top_n보다 조금 더 저장해도 됨)
    payload = []
    for r in results[: max(top_n, 200)]:
        payload.append(
            {
                "run_id": run.id,
                "symbol": r["symbol"],
                "score": r["score"],
                "tags": r["tags"],
                "explain": r["explain"],
            }
        )

    if payload:
        stmt = insert(ScreenResult).values(payload)
        await db.execute(stmt)
        await db.commit()

    return {
        "ok": True,
        "run_id": run.id,
        "asof_date": str(asof_date),
        "market": market,
        "candidates": len(results),
        "saved": len(payload),
        "top": results[: min(top_n, len(results))],
        "stats": stats,
    }