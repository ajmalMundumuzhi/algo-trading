
from app.agents.head_of_desk.agreement import evaluate_agreement


def make_inputs(
    strategy_direction="BUY",
    technical_trend="bullish",
    news_sentiments=None,
    severity_counts=None,
    research_projects=None,
    news_symbols=None,
    critical_symbols=None,
):
    if news_sentiments is None:
        news_sentiments = ["positive"]

    if severity_counts is None:
        severity_counts = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
        }

    if research_projects is None:
        research_projects = [
            {
                "symbol": "BTC",
                "identified_risks": [],
                "evidence": {},
            }
        ]

    if news_symbols is None:
        news_symbols = ["BTC"] * len(news_sentiments)

    if critical_symbols is None:
        critical_symbols = (
            [news_symbols[0]]
            if severity_counts.get("critical", 0) > 0 and news_symbols
            else []
        )

    technical_report = {
        "status": "ok",
        "symbol": "BTC",
        "technical_analysis": {
            "status": "ok",
            "trend": {
                "trend": technical_trend,
            },
            "crossover": {
                "crossover": technical_trend,
            },
        },
    }

    articles = []

    for sentiment, symbol in zip(news_sentiments, news_symbols):
        articles.append(
            {
                "sentiment": {
                    "sentiment": sentiment,
                },
                "severity": {
                    "severity": "critical"
                    if symbol in critical_symbols
                    else "low",
                },
                "affected_coins": [
                    {
                        "symbol": symbol,
                        "name": symbol,
                    }
                ],
            }
        )

    news_report = {
        "status": "ok",
        "analysis": {
            "severity_counts": severity_counts,
        },
        "articles": articles,
    }

    research_report = {
        "projects": research_projects,
    }

    strategy_signal = {
        "symbol": "BTC",
        "direction": strategy_direction,
    }

    return (
        technical_report,
        news_report,
        research_report,
        strategy_signal,
    )


def run_agreement(
    strategy_direction="BUY",
    technical_trend="bullish",
    news_sentiments=None,
    severity_counts=None,
    research_projects=None,
    news_symbols=None,
    critical_symbols=None,
):
    inputs = make_inputs(
        strategy_direction=strategy_direction,
        technical_trend=technical_trend,
        news_sentiments=news_sentiments,
        severity_counts=severity_counts,
        research_projects=research_projects,
        news_symbols=news_symbols,
        critical_symbols=critical_symbols,
    )

    return evaluate_agreement(
        technical_report=inputs[0],
        news_report=inputs[1],
        research_report=inputs[2],
        strategy_signal=inputs[3],
        symbol="BTC",
    )


def test_all_agents_support_buy():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive", "positive"],
    )

    assert result.decision == "BUY"
    assert result.agreement_score == 100
    assert "strategy" in result.supporting_agents
    assert "technical" in result.supporting_agents
    assert "news_sentiment" in result.supporting_agents


def test_technical_conflict_produces_hold():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bearish",
        news_sentiments=["positive"],
    )

    assert result.decision == "HOLD"
    assert "technical" in result.conflicting_agents


def test_negative_news_supports_sell():
    result = run_agreement(
        strategy_direction="SELL",
        technical_trend="bearish",
        news_sentiments=["negative", "negative"],
    )

    assert result.decision == "SELL"
    assert result.agreement_score == 100
    assert "news_sentiment" in result.supporting_agents


def test_critical_news_forces_hold():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive"],
        severity_counts={
            "critical": 1,
            "high": 0,
            "medium": 0,
            "low": 0,
        },
    )

    assert result.decision == "HOLD"
    assert any(
        "critical" in risk.lower()
        and "news" in risk.lower()
        for risk in result.risks
    )


def test_critical_research_security_flag_forces_hold():
    research_projects = [
        {
            "symbol": "BTC",
            "identified_risks": [],
            "evidence": {
                "security": {
                    "critical_flags": ["confirmed_hack"],
                }
            },
        }
    ]

    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive"],
        research_projects=research_projects,
    )

    assert result.decision == "HOLD"
    assert any(
        "critical research security flag" in reason.lower()
        for reason in result.reasons
    )


def test_missing_research_project_does_not_block_agreement():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive"],
        research_projects=[],
    )

    assert result.decision == "BUY"
    assert any(
        "no matching small-cap research project" in reason.lower()
        for reason in result.reasons
    )


def test_strategy_hold_produces_hold():
    result = run_agreement(
        strategy_direction="HOLD",
        technical_trend="bullish",
        news_sentiments=["positive"],
    )

    assert result.decision == "HOLD"
    assert result.agreement_score == 0
    assert result.supporting_agents == []
    assert result.conflicting_agents == []


def test_unrelated_news_does_not_confirm_btc():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive"],
        news_symbols=["ETH"],
    )

    assert result.decision == "HOLD"
    assert "news_sentiment" not in result.supporting_agents


def test_unrelated_critical_news_does_not_block_btc():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive", "negative"],
        severity_counts={
            "critical": 1,
            "high": 0,
            "medium": 0,
            "low": 0,
        },
        news_symbols=["BTC", "ETH"],
        critical_symbols=["ETH"],
    )

    assert result.decision == "BUY"
    assert not any(
        "critical" in risk.lower() and "news" in risk.lower()
        for risk in result.risks
    )


def test_matching_critical_news_blocks_btc():
    result = run_agreement(
        strategy_direction="BUY",
        technical_trend="bullish",
        news_sentiments=["positive"],
        severity_counts={
            "critical": 1,
            "high": 0,
            "medium": 0,
            "low": 0,
        },
        news_symbols=["BTC"],
        critical_symbols=["BTC"],
    )

    assert result.decision == "HOLD"
    assert any(
        "critical" in risk.lower() and "news" in risk.lower()
        for risk in result.risks
    )
