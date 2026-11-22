
from datetime import datetime, timedelta, timezone

from app.agents.head_of_desk.validator import validate_reports


NOW = datetime(2026, 11, 22, 12, 0, tzinfo=timezone.utc)


def make_input():
    timestamp = NOW.isoformat()

    return {
        "symbol": "BTC",
        "timeframe": "1h",
        "technical_report": {
            "status": "ok",
            "symbol": "BTC",
            "analyzed_at": timestamp,
            "latest_candle_timestamp": timestamp,
            "technical_analysis": {
                "status": "ok",
                "symbol": "BTC",
                "analyzed_at": timestamp,
                "latest_candle_timestamp": timestamp,
                "trend": {
                    "trend": "bullish",
                },
                "crossover": {
                    "crossover": "bullish",
                },
            },
        },
        "news_report": {
            "pipeline_status": "success",
            "articles": [],
        },
        "research_report": {
            "agent": "small_cap_research",
            "generated_at": timestamp,
            "projects": [
                {
                    "symbol": "BTC",
                    "research_status": "ready",
                    "score": 80,
                }
            ],
        },
        "strategy_signal": {
            "symbol": "BTC",
            "direction": "BUY",
            "entry_price": 90000,
            "stop_loss": 88000,
            "take_profit": 94000,
            "timestamp": timestamp,
        },
    }


def test_all_fresh_reports_are_valid():
    results = validate_reports(make_input(), now=NOW)

    assert len(results) == 4
    assert all(result.is_valid for result in results)
    assert all(result.status == "available" for result in results)


def test_stale_technical_report_is_rejected():
    data = make_input()
    data["technical_report"]["analyzed_at"] = (
        NOW - timedelta(hours=4)
    ).isoformat()

    results = validate_reports(data, now=NOW)

    assert results[0].is_valid is False
    assert results[0].status == "stale"


def test_missing_technical_report_is_rejected():
    data = make_input()
    data["technical_report"] = {}

    results = validate_reports(data, now=NOW)

    assert results[0].is_valid is False
    assert results[0].status == "missing"


def test_technical_symbol_mismatch_is_rejected():
    data = make_input()
    data["technical_report"]["symbol"] = "ETH"

    results = validate_reports(data, now=NOW)

    assert results[0].is_valid is False
    assert any(
        "symbol" in error.lower()
        for error in results[0].errors
    )


def test_failed_news_pipeline_is_rejected():
    data = make_input()
    data["news_report"]["pipeline_status"] = "error"

    results = validate_reports(data, now=NOW)

    assert results[1].is_valid is False
    assert results[1].status == "invalid"


def test_invalid_strategy_prices_are_rejected():
    data = make_input()
    data["strategy_signal"]["stop_loss"] = 91000

    results = validate_reports(data, now=NOW)

    assert results[3].is_valid is False
    assert any(
        "stop_loss" in error
        for error in results[3].errors
    )


def test_research_without_requested_coin_returns_warning():
    data = make_input()
    data["research_report"]["projects"] = [
        {"symbol": "ETH", "research_status": "ready"}
    ]

    results = validate_reports(data, now=NOW)

    assert results[2].is_valid is True
    assert any(
        "not found" in warning
        for warning in results[2].warnings
    )


def test_partial_news_pipeline_is_rejected():
    data = make_input()
    data["news_report"] = {
        "status": "partial",
        "articles": [],
    }

    results = validate_reports(data, now=NOW)

    assert results[1].is_valid is False
    assert results[1].status == "invalid"


def test_real_news_pipeline_ok_status_is_accepted():
    data = make_input()
    data["news_report"] = {
        "status": "ok",
        "articles": [],
    }

    results = validate_reports(data, now=NOW)

    assert results[1].is_valid is True
    assert results[1].status == "available"


def test_technical_report_without_analysis_is_rejected():
    data = make_input()
    data["technical_report"].pop("technical_analysis")

    results = validate_reports(data, now=NOW)

    assert results[0].is_valid is False
    assert any(
        "technical analysis data is missing" in error.lower()
        for error in results[0].errors
    )


def test_failed_technical_status_is_rejected():
    data = make_input()
    data["technical_report"]["status"] = "insufficient_data"

    results = validate_reports(data, now=NOW)

    assert results[0].is_valid is False
    assert results[0].status == "invalid"
