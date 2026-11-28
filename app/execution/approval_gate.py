
from decimal import Decimal
from typing import Any


class ExecutionApprovalError(PermissionError):
    pass


def get_approved_quantity(
    proposal: Any,
    risk_assessment: Any,
) -> Decimal:
    if getattr(proposal, "human_approval_required", None) is not True:
        raise ExecutionApprovalError(
            "Explicit human approval is required"
        )

    if getattr(proposal, "approval_status", None) != "approved":
        raise ExecutionApprovalError(
            "Proposal has not received human approval"
        )

    if getattr(proposal, "risk_validation_status", None) != "approved":
        raise ExecutionApprovalError(
            "Proposal has not passed risk validation"
        )

    if getattr(risk_assessment, "status", None) != "approved":
        raise ExecutionApprovalError(
            "Risk Engine rejected the trade"
        )

    proposal_symbol = getattr(proposal, "symbol", None)
    assessment_symbol = getattr(risk_assessment, "symbol", None)

    if proposal_symbol != assessment_symbol:
        raise ExecutionApprovalError(
            "Proposal and risk assessment symbols do not match"
        )

    proposal_direction = getattr(proposal, "decision", None)
    assessment_direction = getattr(risk_assessment, "direction", None)

    if proposal_direction != assessment_direction:
        raise ExecutionApprovalError(
            "Proposal and risk assessment directions do not match"
        )

    quantity = getattr(risk_assessment, "quantity", None)

    if quantity is None:
        raise ExecutionApprovalError(
            "Risk assessment did not provide a position quantity"
        )

    approved_quantity = Decimal(str(quantity))

    if not approved_quantity.is_finite() or approved_quantity <= 0:
        raise ExecutionApprovalError(
            "Risk assessment returned an invalid position quantity"
        )

    return approved_quantity
