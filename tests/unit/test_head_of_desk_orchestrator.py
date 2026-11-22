
import pytest

from app.agents.head_of_desk import orchestrator as orchestrator_module
from app.agents.head_of_desk.orchestrator import HeadOfDeskOrchestrator
from app.agents.head_of_desk.schemas import (
    AgentAgreement,
    ReportValidationResult,
)


def make_valid_reports():
    technical_report = {
        "status": "ok",
        "symbol": "BTC",
        "technical_analysis": {
            "status": "ok",
            "trend": {
                "trend": "bullish",
            },
            "crossover": {
                "crossover": "bullish",
            },
            "analyzed_at": "2026-11-22T10:00:00+00:00",
        },
    }

    news_report = {
        "status": "ok",
        "articles": [
            {
                "sentiment": {
                    "sentiment": "positive",
                },
                "severity": {
                    "severity": "low",
                },
                "affected_coins": [
                    {
                        "symbol": "BTC",
                        "name": "Bitcoin",
                    }
                ],
            }
        ],
    }

    research_report = {
        "agent": "small_cap_research",
        "projects": [
            {
                "symbol": "BTC",
                "identified_risks": [],
                "evidence": {},
            }
        ],
        "generated_at": "2026-11-22T10:00:00+00:00",
    }

    strategy_signal = {
        "symbol": "BTC",
        "direction": "BUY",
        "entry": 100000,
        "stop_loss": 98000,
        "take_profit": 104000,
        "strategy_id": "trial_strategy",
        "timestamp": "2026-11-22T10:00:00+00:00",
    }

    return (
        technical_report,
        news_report,
        research_report,
        strategy_signal,
    )


def make_validation_results(valid=True):
    agents = [
        "technical",
        "news",
        "research",
        "strategy",
    ]

    return [
        ReportValidationResult(
            agent=agent,
            is_valid=valid,
            status="available" if valid else "invalid",
            errors=[] if valid else ["Test validation failure"],
        )
        for agent in agents
    ]


def make_agreement(decision="BUY"):
    return AgentAgreement(
        decision=decision,
        agreement_score=100 if decision != "HOLD" else 0,
        supporting_agents=(
            ["strategy", "technical", "news_sentiment"]
            if decision != "HOLD"
            else []
        ),
        conflicting_agents=[],
        reasons=["Test agreement result"],
        risks=[],
    )


class FakeStrategyEngine:

    def __init__(self, signal=None):
        self.signal = signal or make_valid_reports()[3]
        self.evaluate_calls = []
        self.execute_calls = 0

    def evaluate(self, strategy_id, symbol, candles):
        self.evaluate_calls.append(
            {
                "strategy_id": strategy_id,
                "symbol": symbol,
                "candles": candles,
            }
        )
        return self.signal

    def execute(self, *args, **kwargs):
        self.execute_calls += 1
        raise AssertionError(
            "Head of Desk must not execute orders"
        )


def make_orchestrator(
    technical_runner,
    news_runner,
    research_runner,
    strategy_engine=None,
):
    return HeadOfDeskOrchestrator(
        exchange="test_exchange",
        strategy_engine=strategy_engine or FakeStrategyEngine(),
        strategy_id="trial_strategy",
        technical_runner=technical_runner,
        news_runner=news_runner,
        research_runner=research_runner,
        research_max_candidates=5,
    )


def patch_valid_validation(monkeypatch):
    monkeypatch.setattr(
        orchestrator_module,
        "validate_reports",
        lambda validation_input: make_validation_results(),
    )


def patch_agreement(monkeypatch, decision="BUY"):
    monkeypatch.setattr(
        orchestrator_module,
        "evaluate_agreement",
        lambda **kwargs: make_agreement(decision),
    )


@pytest.mark.asyncio
async def test_all_agents_are_invoked_and_proposal_is_created(
    monkeypatch,
):
    patch_valid_validation(monkeypatch)
    patch_agreement(monkeypatch)

    calls = {
        "technical": 0,
        "news": 0,
        "research": 0,
    }

    async def technical_runner(
        exchange,
        symbol,
        timeframe,
    ):
        calls["technical"] += 1
        assert exchange == "test_exchange"
        assert symbol == "BTC"
        assert timeframe == "1h"
        return make_valid_reports()[0]

    async def news_runner():
        calls["news"] += 1
        return make_valid_reports()[1]

    async def research_runner(max_candidates):
        calls["research"] += 1
        assert max_candidates == 5
        return make_valid_reports()[2]

    strategy_engine = FakeStrategyEngine()

    orchestrator = make_orchestrator(
        technical_runner,
        news_runner,
        research_runner,
        strategy_engine,
    )

    candles = [{"close": 100000}]

    result = await orchestrator.run(
        symbol="btc",
        timeframe="1h",
        candles=candles,
    )

    assert calls == {
        "technical": 1,
        "news": 1,
        "research": 1,
    }

    assert len(strategy_engine.evaluate_calls) == 1
    assert result.status == "proposal_ready"
    assert result.symbol == "BTC"
    assert result.timeframe == "1h"
    assert result.proposal is not None
    assert result.proposal.decision == "BUY"
    assert len(result.report_validation) == 4


@pytest.mark.asyncio
async def test_invalid_reports_are_rejected(monkeypatch):
    monkeypatch.setattr(
        orchestrator_module,
        "validate_reports",
        lambda validation_input: make_validation_results(
            valid=False
        ),
    )

    technical, news, research, strategy = make_valid_reports()

    orchestrator = make_orchestrator(
        lambda **kwargs: technical,
        lambda: news,
        lambda **kwargs: research,
        FakeStrategyEngine(strategy),
    )

    result = await orchestrator.run(
        symbol="BTC",
        timeframe="1h",
        candles=[{"close": 100000}],
    )

    assert result.status == "rejected"
    assert result.proposal is None
    assert result.report_validation
    assert any(
        "validation failure" in reason.lower()
        for reason in result.reasons
    )


@pytest.mark.asyncio
async def test_agent_failure_does_not_create_proposal(monkeypatch):
    def invalid_if_missing(validation_input):
        return make_validation_results(
            valid=bool(validation_input.technical_report)
        )

    monkeypatch.setattr(
        orchestrator_module,
        "validate_reports",
        invalid_if_missing,
    )

    async def failing_technical_runner(**kwargs):
        raise RuntimeError("Technical service unavailable")

    async def news_runner():
        return make_valid_reports()[1]

    async def research_runner(**kwargs):
        return make_valid_reports()[2]

    orchestrator = make_orchestrator(
        failing_technical_runner,
        news_runner,
        research_runner,
    )

    result = await orchestrator.run(
        symbol="BTC",
        timeframe="1h",
        candles=[{"close": 100000}],
    )

    assert result.status == "rejected"
    assert result.proposal is None


@pytest.mark.asyncio
async def test_strategy_engine_failure_does_not_create_proposal(
    monkeypatch,
):
    monkeypatch.setattr(
        orchestrator_module,
        "validate_reports",
        lambda validation_input: make_validation_results(
            valid=False
        ),
    )

    technical, news, research, _ = make_valid_reports()

    class FailingStrategyEngine:

        def evaluate(self, **kwargs):
            raise RuntimeError("Strategy evaluation failed")

    orchestrator = make_orchestrator(
        lambda **kwargs: technical,
        lambda: news,
        lambda **kwargs: research,
        FailingStrategyEngine(),
    )

    result = await orchestrator.run(
        symbol="BTC",
        timeframe="1h",
        candles=[{"close": 100000}],
    )

    assert result.status == "rejected"
    assert result.proposal is None


@pytest.mark.asyncio
async def test_hold_agreement_does_not_create_proposal(monkeypatch):
    patch_valid_validation(monkeypatch)
    patch_agreement(monkeypatch, decision="HOLD")

    technical, news, research, strategy = make_valid_reports()

    orchestrator = make_orchestrator(
        lambda **kwargs: technical,
        lambda: news,
        lambda **kwargs: research,
        FakeStrategyEngine(strategy),
    )

    result = await orchestrator.run(
        symbol="BTC",
        timeframe="1h",
        candles=[{"close": 100000}],
    )

    assert result.status == "hold"
    assert result.proposal is None
    assert result.agreement.decision == "HOLD"


@pytest.mark.asyncio
async def test_proposal_requires_human_approval_and_no_execution(
    monkeypatch,
):
    patch_valid_validation(monkeypatch)
    patch_agreement(monkeypatch)

    technical, news, research, strategy = make_valid_reports()

    strategy_engine = FakeStrategyEngine(strategy)

    orchestrator = make_orchestrator(
        lambda **kwargs: technical,
        lambda: news,
        lambda **kwargs: research,
        strategy_engine,
    )

    result = await orchestrator.run(
        symbol="BTC",
        timeframe="1h",
        candles=[{"close": 100000}],
    )

    assert result.status == "proposal_ready"

    proposal = result.proposal

    assert proposal is not None
    assert proposal.risk_validation_status == "pending"
    assert proposal.human_approval_required is True
    assert proposal.approval_status == "pending"

    assert proposal.entry_price == 100000
    assert proposal.stop_loss == 98000
    assert proposal.take_profit == 104000

    assert strategy_engine.execute_calls == 0


@pytest.mark.asyncio
async def test_missing_candles_rejects_request_without_running_agents():
    calls = {
        "technical": 0,
        "news": 0,
        "research": 0,
    }

    def technical_runner(**kwargs):
        calls["technical"] += 1
        return {}

    def news_runner():
        calls["news"] += 1
        return {}

    def research_runner(**kwargs):
        calls["research"] += 1
        return {}

    orchestrator = make_orchestrator(
        technical_runner,
        news_runner,
        research_runner,
    )

    result = await orchestrator.run(
        symbol="BTC",
        timeframe="1h",
        candles=[],
    )

    assert result.status == "rejected"
    assert result.proposal is None
    assert calls == {
        "technical": 0,
        "news": 0,
        "research": 0,
    }
