from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from pykrx import stock


def resolve_asof_date() -> str:
    """
    매일 오전 10시 실행 기준:
    - '오늘'이 영업일이어도 일봉은 장중이라 미확정일 수 있으니
    - 기본은 '어제'를 기준으로 가장 가까운 '이전 영업일'을 구한다.
    """
    base = (date.today() - timedelta(days=1)).strftime("%Y%m%d")
    # prev=True: 휴일이면 '이전' 영업일 선택
    return stock.get_nearest_business_day_in_a_week(base, prev=True)


def fetch_ohlcv_by_ticker(asof_yyyymmdd: str, market: str = "ALL", limit: int = 30) -> list[dict[str, Any]]:
    """
    특정일자 전체 종목 OHLCV를 DataFrame으로 받고, JSON 리스트로 변환.
    """
    df = stock.get_market_ohlcv_by_ticker(asof_yyyymmdd, market=market)
    if df is None or df.empty:
        return []

    df = df.reset_index()  # ticker가 index로 오는 케이스 대응
    cols = [c for c in df.columns]

    # 흔히 들어오는 컬럼: 티커/시가/고가/저가/종가/거래량/거래대금/등락률 등
    rows: list[dict[str, Any]] = []
    for _, r in df.head(max(1, limit)).iterrows():
        item = {c: _safe_json_value(r[c]) for c in cols}
        rows.append(item)
    return rows


def _safe_json_value(v: Any) -> Any:
    try:
        if hasattr(v, "item"):
            return v.item()
    except Exception:
        pass
    return v