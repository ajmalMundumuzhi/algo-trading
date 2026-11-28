
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.head_of_desk.orchestrator import HeadOfDeskOrchestrator
from app.agents.head_of_desk.proposal_repository import (
    ProposalPersistenceError,
    persist_trade_proposal,
)
from app.agents.market_data.collector import fetch_market_snapshot
from app.agents.news_sentiment.pipeline import run_news_analysis
from app.agents.research.pipeline import run_research_pipeline
from app.agents.strategy.engine import StrategyEngine
from app.agents.strategy.registry import StrategyRegistry
from app.agents.strategy.strategies.trial_strategy import TrialStrategy
from app.agents.technical.pipeline import run_technical_analysis
from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.integrations.exchange.client import create_exchange_client
from app.models.exchange_account import ExchangeAccount
from app.models.user import User


router = APIRouter()


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    symbol: str = Field(min_length=3, max_length=30)
    timeframe: str = Field(default="1h")
    exchange_account_id: UUID


async def technical_runner(exchange, symbol, timeframe):
    report = await run_technical_analysis(
        exchange=exchange,
        symbol=symbol,
        timeframe=timeframe,
    )

    analyzed_at = datetime.now(timezone.utc).isoformat()
    report["analyzed_at"] = analyzed_at

    return report


@router.post("/run")
async def run_analysis(
    payload: AnalysisRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    symbol = payload.symbol.strip().upper()
    timeframe = payload.timeframe.strip()

    account = db.execute(
        select(ExchangeAccount).where(
            ExchangeAccount.id == payload.exchange_account_id,
            ExchangeAccount.is_active.is_(True),
            ExchangeAccount.environment == "paper",
        )
    ).scalar_one_or_none()

    if account is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active paper exchange account not found",
        )

    exchange = None

    try:
        exchange = create_exchange_client()

        snapshot = await fetch_market_snapshot(
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
            limit=100,
        )

        candles = snapshot["candles"]

        if not candles:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No valid closed candles were available",
            )

        registry = StrategyRegistry()
        registry.register(TrialStrategy())

        strategy_engine = StrategyEngine(registry)

        orchestrator = HeadOfDeskOrchestrator(
            exchange=exchange,
            strategy_engine=strategy_engine,
            strategy_id="trial_ema_rsi",
            technical_runner=technical_runner,
            news_runner=run_news_analysis,
            research_runner=run_research_pipeline,
        )

        result = await orchestrator.run(
            symbol=symbol,
            timeframe=timeframe,
            candles=candles,
        )

        persisted = False
        proposal_id = None

        if result.status == "proposal_ready" and result.proposal:
            try:
                record = persist_trade_proposal(
                    session=db,
                    proposal=result.proposal,
                    exchange_account_id=account.id,
                )

                persisted = True
                proposal_id = record.proposal_id

            except ProposalPersistenceError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=str(exc),
                ) from exc

        return {
            "status": result.status,
            "symbol": symbol,
            "timeframe": timeframe,
            "proposal_persisted": persisted,
            "proposal_id": proposal_id,
            "analysis": result.model_dump(mode="json"),
        }

    except HTTPException:
        raise

    except Exception as exc:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Analysis failed: {str(exc)}",
        ) from exc

    finally:
        if exchange is not None:
            await exchange.close()
