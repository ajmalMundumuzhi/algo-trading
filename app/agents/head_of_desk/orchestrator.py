
import asyncio
import inspect
import logging
from datetime import datetime, timezone
from typing import Any, Callable
from uuid import uuid4

from app.agents.head_of_desk.agreement import evaluate_agreement
from app.agents.head_of_desk.schemas import (
    AgentAgreement,
    HeadOfDeskInput,
    HeadOfDeskResult,
    ReportValidationResult,
    TradeProposal,
)
from app.agents.head_of_desk.validator import validate_reports


logger = logging.getLogger(__name__)


class HeadOfDeskOrchestrator:

    def __init__(
        self,
        exchange: Any,
        strategy_engine: Any,
        strategy_id: str,
        technical_runner: Callable,
        news_runner: Callable,
        research_runner: Callable,
        research_max_candidates: int = 5,
    ):
        if exchange is None:
            raise ValueError("Exchange dependency is required")

        if strategy_engine is None:
            raise ValueError("Strategy engine is required")

        if not strategy_id:
            raise ValueError("Strategy ID is required")

        self.exchange = exchange
        self.strategy_engine = strategy_engine
        self.strategy_id = strategy_id
        self.technical_runner = technical_runner
        self.news_runner = news_runner
        self.research_runner = research_runner
        self.research_max_candidates = research_max_candidates

    async def _run_agent(
        self,
        runner: Callable,
        **kwargs,
    ) -> Any:
        result = runner(**kwargs)

        if inspect.isawaitable(result):
            return await result

        return result

    async def _collect_reports(
        self,
        symbol: str,
        timeframe: str,
        candles: list[dict],
    ) -> dict:
        tasks = {
            "technical": self._run_agent(
                self.technical_runner,
                exchange=self.exchange,
                symbol=symbol,
                timeframe=timeframe,
            ),
            "news": self._run_agent(
                self.news_runner,
            ),
            "research": self._run_agent(
                self.research_runner,
                max_candidates=self.research_max_candidates,
            ),
        }

        names = list(tasks.keys())

        results = await asyncio.gather(
            *tasks.values(),
            return_exceptions=True,
        )

        reports = {}

        for name, result in zip(names, results):
            if isinstance(result, BaseException):
                logger.error(
                    "Head of Desk failed to collect %s report: %s",
                    name,
                    result,
                    exc_info=(
                        type(result),
                        result,
                        result.__traceback__,
                    ),
                )
                reports[name] = None
            elif isinstance(result, dict):
                reports[name] = result
            else:
                logger.warning(
                    "Head of Desk received an invalid %s report type: %s",
                    name,
                    type(result).__name__,
                )
                reports[name] = None

        try:
            strategy_signal = self.strategy_engine.evaluate(
                strategy_id=self.strategy_id,
                symbol=symbol,
                candles=candles,
            )

            if hasattr(strategy_signal, "model_dump"):
                strategy_signal = strategy_signal.model_dump(
                    mode="json"
                )

            if not isinstance(strategy_signal, dict):
                raise TypeError(
                    "Strategy engine did not return a dictionary "
                    "or Pydantic model"
                )

            reports["strategy"] = strategy_signal

        except Exception:
            logger.exception(
                "Head of Desk failed to collect strategy signal"
            )
            reports["strategy"] = None

        return reports

    def _create_validation_input(
        self,
        symbol: str,
        timeframe: str,
        reports: dict,
    ) -> HeadOfDeskInput:
        technical_report = reports.get("technical")
        news_report = reports.get("news")
        research_report = reports.get("research")
        strategy_signal = reports.get("strategy")

        if not isinstance(technical_report, dict):
            technical_report = {}

        if not isinstance(news_report, dict):
            news_report = {}

        if not isinstance(research_report, dict):
            research_report = {}

        if not isinstance(strategy_signal, dict):
            strategy_signal = {}

        strategy_for_validation = dict(strategy_signal)

        if (
            "entry_price" not in strategy_for_validation
            and "entry" in strategy_for_validation
        ):
            strategy_for_validation["entry_price"] = (
                strategy_for_validation["entry"]
            )

        return HeadOfDeskInput(
            symbol=symbol,
            timeframe=timeframe,
            technical_report=technical_report,
            news_report=news_report,
            research_report=research_report,
            strategy_signal=strategy_for_validation,
        )

    def _create_failure_result(
        self,
        symbol: str,
        timeframe: str,
        message: str,
        validation_results: list[ReportValidationResult] | None = None,
    ) -> HeadOfDeskResult:
        return HeadOfDeskResult(
            status="rejected",
            symbol=symbol,
            timeframe=timeframe,
            report_validation=validation_results or [],
            reasons=[message],
        )

    def _create_hold_result(
        self,
        symbol: str,
        timeframe: str,
        agreement: AgentAgreement,
        validation_results: list[ReportValidationResult],
    ) -> HeadOfDeskResult:
        return HeadOfDeskResult(
            status="hold",
            symbol=symbol,
            timeframe=timeframe,
            agreement=agreement,
            report_validation=validation_results,
            reasons=agreement.reasons,
        )

    def _create_proposal(
        self,
        symbol: str,
        timeframe: str,
        strategy_signal: dict,
        agreement: AgentAgreement,
        reports: dict,
    ) -> TradeProposal | None:
        if agreement.decision not in {"BUY", "SELL"}:
            return None

        entry = strategy_signal.get(
            "entry_price",
            strategy_signal.get("entry"),
        )

        stop_loss = strategy_signal.get("stop_loss")
        take_profit = strategy_signal.get("take_profit")

        if (
            entry is None
            or stop_loss is None
            or take_profit is None
        ):
            return None

        try:
            return TradeProposal(
                proposal_id=str(uuid4()),
                symbol=symbol,
                timeframe=timeframe,
                decision=agreement.decision,
                entry_price=float(entry),
                stop_loss=float(stop_loss),
                take_profit=float(take_profit),
                strategy_id=strategy_signal.get(
                    "strategy_id",
                    self.strategy_id,
                ),
                agreement_score=agreement.agreement_score,
                supporting_agents=agreement.supporting_agents,
                conflicting_agents=agreement.conflicting_agents,
                reasons=agreement.reasons,
                risks=agreement.risks,
                evidence={
                    "technical": reports["technical"],
                    "news": reports["news"],
                    "research": reports["research"],
                    "strategy": strategy_signal,
                },
                risk_validation_status="pending",
                human_approval_required=True,
                approval_status="pending",
            )
        except (ValueError, TypeError) as exc:
            logger.warning(
                "Trade proposal could not be created: %s",
                exc,
            )
            return None

    async def run(
        self,
        symbol: str,
        timeframe: str,
        candles: list[dict],
    ) -> HeadOfDeskResult:
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("Symbol cannot be empty")

        if not isinstance(timeframe, str) or not timeframe.strip():
            raise ValueError("Timeframe cannot be empty")

        symbol = symbol.strip().upper()
        timeframe = timeframe.strip()

        if not isinstance(candles, list) or not candles:
            return self._create_failure_result(
                symbol,
                timeframe,
                "No candles supplied to Head of Desk",
            )

        reports = await self._collect_reports(
            symbol=symbol,
            timeframe=timeframe,
            candles=candles,
        )

        try:
            validation_input = self._create_validation_input(
                symbol=symbol,
                timeframe=timeframe,
                reports=reports,
            )

            validation_results = validate_reports(validation_input)

        except Exception:
            logger.exception(
                "Head of Desk report validation failed"
            )

            return self._create_failure_result(
                symbol,
                timeframe,
                "Report validation could not be completed",
            )

        invalid_reports = [
            result
            for result in validation_results
            if not result.is_valid
        ]

        if invalid_reports:
            reasons = [
                f"{result.agent}: {', '.join(result.errors)}"
                for result in invalid_reports
            ]

            return self._create_failure_result(
                symbol,
                timeframe,
                "Required agent reports failed validation",
                validation_results,
            ).model_copy(
                update={"reasons": reasons}
            )

        agreement = evaluate_agreement(
            technical_report=reports["technical"],
            news_report=reports["news"],
            research_report=reports["research"],
            strategy_signal=reports["strategy"],
            symbol=symbol,
        )

        if agreement.decision == "HOLD":
            return self._create_hold_result(
                symbol,
                timeframe,
                agreement,
                validation_results,
            )

        proposal = self._create_proposal(
            symbol=symbol,
            timeframe=timeframe,
            strategy_signal=reports["strategy"],
            agreement=agreement,
            reports=reports,
        )

        if proposal is None:
            return self._create_hold_result(
                symbol,
                timeframe,
                AgentAgreement(
                    decision="HOLD",
                    agreement_score=agreement.agreement_score,
                    supporting_agents=agreement.supporting_agents,
                    conflicting_agents=agreement.conflicting_agents,
                    reasons=agreement.reasons + [
                        "A complete trade proposal could not be created"
                    ],
                    risks=agreement.risks,
                ),
                validation_results,
            )

        return HeadOfDeskResult(
            status="proposal_ready",
            symbol=symbol,
            timeframe=timeframe,
            proposal=proposal,
            agreement=agreement,
            report_validation=validation_results,
            reasons=[
                "Trade proposal generated",
                "Risk validation is pending",
                "Human approval is required",
                "No order has been executed",
            ],
            generated_at=datetime.now(timezone.utc),
        )
