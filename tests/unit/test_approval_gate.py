
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.execution.approval_gate import (
    ExecutionApprovalError,
    get_approved_quantity,
)


@pytest.fixture
def approved_proposal():
    return SimpleNamespace(
        proposal_id="proposal-001",
        symbol="ETH/USDT",
        decision="BUY",
        human_approval_required=True,
        approval_status="approved",
        risk_validation_status="approved",
    )


@pytest.fixture
def approved_risk_assessment():
    return SimpleNamespace(
        symbol="ETH/USDT",
        direction="BUY",
        status="approved",
        quantity=Decimal("9.09"),
    )


def test_approved_proposal_returns_risk_quantity(
    approved_proposal,
    approved_risk_assessment,
):
    quantity = get_approved_quantity(
        approved_proposal,
        approved_risk_assessment,
    )

    assert quantity == Decimal("9.09")


def test_pending_human_approval_is_blocked(
    approved_proposal,
    approved_risk_assessment,
):
    approved_proposal.approval_status = "pending"

    with pytest.raises(ExecutionApprovalError):
        get_approved_quantity(
            approved_proposal,
            approved_risk_assessment,
        )


def test_rejected_risk_assessment_is_blocked(
    approved_proposal,
    approved_risk_assessment,
):
    approved_risk_assessment.status = "rejected"

    with pytest.raises(ExecutionApprovalError):
        get_approved_quantity(
            approved_proposal,
            approved_risk_assessment,
        )


def test_symbol_mismatch_is_blocked(
    approved_proposal,
    approved_risk_assessment,
):
    approved_risk_assessment.symbol = "BTC/USDT"

    with pytest.raises(ExecutionApprovalError):
        get_approved_quantity(
            approved_proposal,
            approved_risk_assessment,
        )


def test_invalid_risk_quantity_is_blocked(
    approved_proposal,
    approved_risk_assessment,
):
    approved_risk_assessment.quantity = Decimal("0")

    with pytest.raises(ExecutionApprovalError):
        get_approved_quantity(
            approved_proposal,
            approved_risk_assessment,
        )
