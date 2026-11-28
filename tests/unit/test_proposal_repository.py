
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.head_of_desk.proposal_repository import (
    ProposalPersistenceError,
    persist_trade_proposal,
)
from app.agents.head_of_desk.schemas import TradeProposal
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
        account_name="Proposal Repository Test",
        environment="paper",
        quote_currency="USDT",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.commit()

    return account


def build_buy_proposal(
    proposal_id="TEST-BUY-001",
    **overrides,
):
    data = {
        "proposal_id": proposal_id,
        "symbol": "BTC/USDT",
        "timeframe": "1h",
        "decision": "BUY",
        "entry_price": 90000,
        "stop_loss": 88000,
        "take_profit": 95000,
        "strategy_id": "trial_ema_strategy",
        "agreement_score": 75,
        "supporting_agents": ["technical", "strategy"],
        "conflicting_agents": ["news"],
        "reasons": ["EMA crossover confirmed"],
        "risks": ["Market volatility"],
        "evidence": {
            "rsi": 55,
            "ema_fast": 90100,
            "ema_slow": 89900,
        },
    }

    data.update(overrides)

    return TradeProposal(**data)


def test_persists_buy_proposal(db_session, paper_account):
    proposal = build_buy_proposal()

    record = persist_trade_proposal(
        db_session,
        proposal,
        paper_account.id,
    )

    saved = db_session.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id == proposal.proposal_id
        )
    ).scalar_one()

    assert record.id is not None
    assert saved.exchange_account_id == paper_account.id
    assert saved.execution_status == "pending"
    assert saved.executed_at is None
    assert saved.symbol == "BTC/USDT"
    assert saved.decision == "BUY"
    assert saved.entry_price == Decimal("90000")
    assert saved.stop_loss == Decimal("88000")
    assert saved.take_profit == Decimal("95000")
    assert saved.strategy_id == "trial_ema_strategy"


def test_persists_sell_proposal(db_session, paper_account):
    proposal = TradeProposal(
        proposal_id="TEST-SELL-001",
        symbol="ETH/USDT",
        timeframe="1h",
        decision="SELL",
        entry_price=3000,
        stop_loss=3100,
        take_profit=2800,
        agreement_score=82,
    )

    record = persist_trade_proposal(
        db_session,
        proposal,
        paper_account.id,
    )

    assert record.decision == "SELL"
    assert record.exchange_account_id == paper_account.id
    assert record.entry_price == Decimal("3000")
    assert record.stop_loss == Decimal("3100")
    assert record.take_profit == Decimal("2800")


def test_preserves_agreement_score_and_agent_evidence(
    db_session,
    paper_account,
):
    proposal = build_buy_proposal(agreement_score=75)

    record = persist_trade_proposal(
        db_session,
        proposal,
        paper_account.id,
    )

    assert record.agreement_score == Decimal("75")
    assert record.supporting_agents == ["technical", "strategy"]
    assert record.conflicting_agents == ["news"]
    assert record.reasons == ["EMA crossover confirmed"]
    assert record.risks == ["Market volatility"]
    assert record.evidence["rsi"] == 55


def test_new_proposal_always_starts_pending(
    db_session,
    paper_account,
):
    proposal = build_buy_proposal(
        proposal_id="TEST-PENDING-001",
        approval_status="approved",
        risk_validation_status="approved",
        human_approval_required=False,
    )

    record = persist_trade_proposal(
        db_session,
        proposal,
        paper_account.id,
    )

    assert record.approval_status == "pending"
    assert record.risk_validation_status == "pending"
    assert record.human_approval_required is True
    assert record.approved_by is None
    assert record.approved_at is None
    assert record.rejected_by is None
    assert record.rejected_at is None
    assert record.risk_assessment is None
    assert record.risk_assessed_at is None
    assert record.execution_status == "pending"
    assert record.executed_at is None


def test_duplicate_proposal_id_is_rejected(
    db_session,
    paper_account,
):
    proposal = build_buy_proposal(
        proposal_id="TEST-DUPLICATE-001",
    )

    persist_trade_proposal(
        db_session,
        proposal,
        paper_account.id,
    )

    with pytest.raises(
        ProposalPersistenceError,
        match="already exists",
    ):
        persist_trade_proposal(
            db_session,
            proposal,
            paper_account.id,
        )


def test_invalid_buy_proposal_is_rejected():
    with pytest.raises(ValidationError):
        build_buy_proposal(stop_loss=91000)
