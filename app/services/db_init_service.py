from app.core.db import engine, Base  # Base에 모델이 import 되어야 테이블이 생성됨
from app.models.symbol import Symbol  # noqa: F401
from app.models.daily_bar import DailyBar  # noqa: F401

from app.models.screen_run import ScreenRun  # noqa: F401
from app.models.screen_result import ScreenResult  # noqa: F401

async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)