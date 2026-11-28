
import asyncio
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.head_of_desk.schemas import TradeProposal
from app.api.routes import analysis
from app.core.database import engine
from app.models.exchange_account import ExchangeAccount
from app.models.trade_proposal import TradeProposalRecord


@pytest.fixture
def db_session():
    connection = engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )

    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def paper_account(db_session):
    account = ExchangeAccount(
        exchange_name="binance",
        account_name="Analysis Integration Test",
        environment="paper",
        quote_currency="USDT",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.commit()

    return account


def test_analysis_route_persists_pending_proposal(
    db_session,
    paper_account,
    monkeypatch,
):
    proposal = TradeProposal(
        proposal_id="ANALYSIS-INTEGRATION-001",
        symbol="BTC/USDT",
        timeframe="1h",
        decision="BUY",
        entry_price=90000,
        stop_loss=88000,
        take_profit=95000,
        strategy_id="trial_ema_strategy",
        agreement_score=75,
        supporting_agents=["technical", "strategy"],
        conflicting_agents=[],
        reasons=["EMA crossover confirmed"],
        risks=["Market volatility"],
        evidence={"rsi": 55},
    )

    class FakeExchange:
        def __init__(self):
            self.closed = False

        async def close(self):
            self.closed = True

    fake_exchange = FakeExchange()

    async def fake_fetch_market_snapshot(**kwargs):
        return {"candles": [{"close": 90000}]}

    class FakeOrchestrator:
        def __init__(self, **kwargs):
            pass

        async def run(self, **kwargs):
            return SimpleNamespace(
                status="proposal_ready",
                proposal=proposal,
                model_dump=lambda mode: {
                    "status": "proposal_ready",
                    "proposal": proposal.model_dump(mode="json"),
                },
            )

    monkeypatch.setattr(
        analysis,
        "create_exchange_client",
        lambda: fake_exchange,
    )
    monkeypatch.setattr(
        analysis,
        "fetch_market_snapshot",
        fake_fetch_market_snapshot,
    )
    monkeypatch.setattr(
        analysis,
        "HeadOfDeskOrchestrator",
        FakeOrchestrator,
    )

    request = analysis.AnalysisRequest(
        symbol="BTC/USDT",
        timeframe="1h",
        exchange_account_id=paper_account.id,
    )

    result = asyncio.run(
        analysis.run_analysis(
            payload=request,
            db=db_session,
            current_user=SimpleNamespace(),
        )
    )

    saved = db_session.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id
            == "ANALYSIS-INTEGRATION-001"
        )
    ).scalar_one()

    assert result["status"] == "proposal_ready"
    assert result["proposal_persisted"] is True
    assert result["proposal_id"] == "ANALYSIS-INTEGRATION-001"

    assert saved.exchange_account_id == paper_account.id
    assert saved.execution_status == "pending"
    assert saved.executed_at is None
    assert saved.decision == "BUY"

    assert fake_exchange.closed is True
