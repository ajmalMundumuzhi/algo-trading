
from app.agents.head_of_desk.agreement import (
    evaluate_agreement,
    extract_technical_direction,
    extract_news_sentiment,
    has_critical_news,
)


def make_technical_report(
    trend: str = "bullish",
    crossover: str = "bullish",
) -> dict:
    return {
        "status": "ok",
        "symbol": "BTC/USDT",
        "technical_analysis": {
            "status": "ok",
            "trend": {
                "trend": trend,
            },
            "crossover": {
                "crossover": crossover,
            },
        },
    }


def make_news_article(
    symbol: str,
    sentiment: str,
    severity: str = "low",
) -> dict:
    return {
        "sentiment": {
            "sentiment": sentiment,
        },
        "severity": {
            "severity": severity,
        },
        "affected_coins": [
            {
                "symbol": symbol,
                "name": symbol,
            }
        ],
    }


def make_strategy_signal(direction: str = "BUY") -> dict:
    return {
        "symbol": "BTC/USDT",
        "direction": direction,
        "timestamp": "2026-11-22T10:00:00+00:00",
        "entry": 90000,
        "stop_loss": 89000,
        "take_profit": 92000,
    }


def make_research_report() -> dict:
    return {
        "agent": "small_cap_research",
        "projects": [],
    }


def test_extract_nested_technical_trend():
    report = make_technical_report(
        trend="bullish",
        crossover="none",
    )

    assert extract_technical_direction(report) == "BUY"


def test_crossover_direction_is_used():
    report = make_technical_report(
        trend="sideways",
        crossover="bearish",
    )

    assert extract_technical_direction(report) == "SELL"


def test_news_sentiment_only_counts_matching_symbol():
    report = {
        "articles": [
            make_news_article("BTC", "positive"),
            make_news_article("ETH", "negative"),
        ]
    }

    assert extract_news_sentiment(report, "BTC/USDT") == "BUY"


def test_unrelated_critical_news_does_not_block_symbol():
    report = {
        "articles": [
            make_news_article(
                "ETH",
                "negative",
                "critical",
            )
        ]
    }

    assert has_critical_news(report, "BTC/USDT") is False


def test_matching_critical_news_is_detected():
    report = {
        "articles": [
            make_news_article(
                "BTC",
                "negative",
                "critical",
            )
        ]
    }

    assert has_critical_news(report, "BTC/USDT") is True


def test_matching_news_and_technical_support_buy():
    result = evaluate_agreement(
        technical_report=make_technical_report(),
        news_report={
            "articles": [
                make_news_article("BTC", "positive")
            ]
        },
        research_report=make_research_report(),
        strategy_signal=make_strategy_signal("BUY"),
        symbol="BTC/USDT",
    )

    assert result.decision == "BUY"
    assert "strategy" in result.supporting_agents
    assert "technical" in result.supporting_agents
    assert "news_sentiment" in result.supporting_agents


def test_conflicting_news_results_in_hold():
    result = evaluate_agreement(
        technical_report=make_technical_report(),
        news_report={
            "articles": [
                make_news_article("BTC", "negative")
            ]
        },
        research_report=make_research_report(),
        strategy_signal=make_strategy_signal("BUY"),
        symbol="BTC/USDT",
    )

    assert result.decision == "HOLD"
    assert "news_sentiment" in result.conflicting_agents


def test_critical_matching_news_results_in_hold():
    result = evaluate_agreement(
        technical_report=make_technical_report(),
        news_report={
            "articles": [
                make_news_article(
                    "BTC",
                    "positive",
                    "critical",
                )
            ]
        },
        research_report=make_research_report(),
        strategy_signal=make_strategy_signal("BUY"),
        symbol="BTC/USDT",
    )

    assert result.decision == "HOLD"
    assert any(
        "Critical" in risk
        for risk in result.risks
    )


def test_missing_symbol_relevant_news_results_in_hold():
    result = evaluate_agreement(
        technical_report=make_technical_report(),
        news_report={
            "articles": [
                make_news_article("ETH", "positive")
            ]
        },
        research_report=make_research_report(),
        strategy_signal=make_strategy_signal("BUY"),
        symbol="BTC/USDT",
    )

    assert result.decision == "HOLD"
    assert not result.supporting_agents.count("news_sentiment")
