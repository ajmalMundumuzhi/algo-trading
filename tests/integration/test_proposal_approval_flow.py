
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.head_of_desk.proposal_repository import (
    persist_trade_proposal,
)
from app.agents.head_of_desk.schemas import TradeProposal
from app.agents.risk.schemas import RiskAssessmentResult
from app.agents.strategy.schemas import StrategySignal
from app.api.routes import proposals as proposal_routes
from app.core.database import engine
from app.models.exchange_account import ExchangeAccount
from app.models.trade_proposal import TradeProposalRecord
from app.models.user import User, UserRole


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
        account_name="Approval Integration Test",
        environment="paper",
        quote_currency="USDT",
        paper_balance=Decimal("10000"),
        is_active=True,
    )

    db_session.add(account)
    db_session.commit()

    return account


@pytest.fixture
def reviewer(db_session):
    user = User(
        email="approval-test@example.com",
        full_name="Approval Test Reviewer",
        password_hash="integration-test-password-hash",
        role=UserRole.ADMIN,
        is_active=True,
    )

    db_session.add(user)
    db_session.commit()

    return user


def test_approval_requires_risk_validation_before_paper_execution(
    db_session,
    paper_account,
    reviewer,
    monkeypatch,
):
    signal = StrategySignal(
        strategy_id="trial_strategy",
        symbol="ETH/USDT",
        direction="BUY",
        entry=Decimal("100"),
        stop_loss=Decimal("89"),
        take_profit=Decimal("122"),
        reason="Test signal",
    )

    proposal = TradeProposal(
        proposal_id="APPROVAL-INTEGRATION-001",
        symbol="ETH/USDT",
        timeframe="1h",
        decision="BUY",
        entry_price=100,
        stop_loss=89,
        take_profit=122,
        strategy_id="trial_strategy",
        agreement_score=75,
        supporting_agents=["technical", "strategy"],
        conflicting_agents=[],
        reasons=["Test approval flow"],
        risks=[],
        evidence={
            "strategy": signal.model_dump(mode="json"),
        },
    )

    persist_trade_proposal(
        session=db_session,
        proposal=proposal,
        exchange_account_id=paper_account.id,
    )

    assessment = RiskAssessmentResult(
        status="approved",
        symbol="ETH/USDT",
        direction="BUY",
        quantity=Decimal("9.09"),
        position_value=Decimal("909"),
    )

    events = []

    class FakeRiskService:
        def __init__(self, session):
            self.session = session

        def assess_proposal(
            self,
            proposal_id,
            exchange_account_id,
        ):
            saved = self.session.execute(
                select(TradeProposalRecord).where(
                    TradeProposalRecord.proposal_id == proposal_id
                )
            ).scalar_one()

            assert saved.approval_status == "pending"
            assert exchange_account_id == paper_account.id

            saved.risk_validation_status = "approved"
            saved.risk_assessment = assessment.model_dump(mode="json")
            self.session.commit()

            events.append("risk_approved")

            return type(
                "RiskResult",
                (),
                {"assessment": assessment},
            )()

    class FakeOrderManager:
        def __init__(self, session, exchange_account_id):
            self.session = session
            assert exchange_account_id == paper_account.id

        def process_signal(
            self,
            signal,
            proposal,
            risk_assessment,
        ):
            assert "risk_approved" in events
            assert proposal.approval_status == "approved"
            assert proposal.risk_validation_status == "approved"
            assert risk_assessment.status == "approved"
            assert signal.symbol == proposal.symbol

            events.append("paper_execution_called")

            return {
                "status": "filled",
                "message": "Paper execution test",
            }

    monkeypatch.setattr(
        proposal_routes,
        "RiskService",
        FakeRiskService,
    )

    monkeypatch.setattr(
        proposal_routes,
        "OrderManager",
        FakeOrderManager,
    )

    result = proposal_routes.approve_proposal(
        proposal_id=proposal.proposal_id,
        request=proposal_routes.ApprovalDecisionRequest(
            note="Integration test approval",
        ),
        db=db_session,
        current_user=reviewer,
    )

    saved = db_session.execute(
        select(TradeProposalRecord).where(
            TradeProposalRecord.proposal_id == proposal.proposal_id
        )
    ).scalar_one()

    assert events == [
        "risk_approved",
        "paper_execution_called",
    ]

    assert result.approval_status == "approved"
    assert result.risk_validation_status == "approved"

    assert saved.approval_status == "approved"
    assert saved.execution_status == "executed"
    assert saved.executed_at is not None
    assert saved.approved_at is not None
    assert saved.approved_by == reviewer.id
