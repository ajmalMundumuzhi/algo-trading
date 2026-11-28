
from decimal import Decimal

from app.agents.risk.position_sizer import calculate_position_size
from app.agents.risk.schemas import (
    RiskAssessmentRequest,
    RiskAssessmentResult,
)


class RiskEngine:
    def evaluate(
        self,
        request: RiskAssessmentRequest,
    ) -> RiskAssessmentResult:
        reasons: list[str] = []

        if request.direction == "BUY":
            if request.stop_loss >= request.entry_price:
                reasons.append(
                    "BUY stop-loss must be below the entry price"
                )

            if (
                request.take_profit is not None
                and request.take_profit <= request.entry_price
            ):
                reasons.append(
                    "BUY take-profit must be above the entry price"
                )

        elif request.direction == "SELL":
            if request.stop_loss <= request.entry_price:
                reasons.append(
                    "SELL stop-loss must be above the entry price"
                )

            if (
                request.take_profit is not None
                and request.take_profit >= request.entry_price
            ):
                reasons.append(
                    "SELL take-profit must be below the entry price"
                )

        if request.daily_loss_pct >= request.risk_limits.max_daily_loss_pct:
            reasons.append("Maximum daily loss limit reached")

        if request.drawdown_pct >= request.risk_limits.max_drawdown_pct:
            reasons.append("Maximum account drawdown limit reached")

        current_positions = request.open_positions

        if len(current_positions) >= request.risk_limits.max_open_positions:
            reasons.append("Maximum open positions limit reached")

        if reasons:
            return self._rejected(request, reasons)

        try:
            sizing = calculate_position_size(
                account_balance=request.account_balance,
                risk_percentage=request.risk_limits.risk_per_trade_pct,
                entry_price=request.entry_price,
                stop_loss=request.stop_loss,
            )
        except ValueError as exc:
            return self._rejected(request, [str(exc)])

        current_total_exposure = sum(
            (position.exposure_value for position in current_positions),
            Decimal("0"),
        )

        current_coin_exposure = sum(
            (
                position.exposure_value
                for position in current_positions
                if position.symbol.upper() == request.symbol.upper()
            ),
            Decimal("0"),
        )

        total_exposure_after_trade = (
            current_total_exposure + sizing.position_value
        )

        coin_exposure_after_trade = (
            current_coin_exposure + sizing.position_value
        )

        max_account_exposure = (
            request.account_balance
            * request.risk_limits.max_account_exposure_pct
            / Decimal("100")
        )

        max_coin_exposure = (
            request.account_balance
            * request.risk_limits.max_coin_exposure_pct
            / Decimal("100")
        )

        if total_exposure_after_trade > max_account_exposure:
            reasons.append("Maximum total account exposure exceeded")

        if coin_exposure_after_trade > max_coin_exposure:
            reasons.append("Maximum per-coin exposure exceeded")

        if reasons:
            return RiskAssessmentResult(
                status="rejected",
                symbol=request.symbol,
                direction=request.direction,
                risk_amount=sizing.risk_amount,
                risk_per_unit=sizing.risk_per_unit,
                quantity=sizing.quantity,
                position_value=sizing.position_value,
                total_exposure_after_trade=total_exposure_after_trade,
                coin_exposure_after_trade=coin_exposure_after_trade,
                reasons=reasons,
            )

        return RiskAssessmentResult(
            status="approved",
            symbol=request.symbol,
            direction=request.direction,
            risk_amount=sizing.risk_amount,
            risk_per_unit=sizing.risk_per_unit,
            quantity=sizing.quantity,
            position_value=sizing.position_value,
            total_exposure_after_trade=total_exposure_after_trade,
            coin_exposure_after_trade=coin_exposure_after_trade,
            reasons=["All configured risk checks passed"],
        )

    @staticmethod
    def _rejected(
        request: RiskAssessmentRequest,
        reasons: list[str],
    ) -> RiskAssessmentResult:
        return RiskAssessmentResult(
            status="rejected",
            symbol=request.symbol,
            direction=request.direction,
            reasons=reasons,
        )
