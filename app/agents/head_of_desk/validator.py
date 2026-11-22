
from datetime import datetime, timedelta, timezone
from typing import Any

from app.agents.head_of_desk.schemas import (
    HeadOfDeskInput,
    ReportValidationResult,
)


TECHNICAL_MAX_AGE_MINUTES = 180
STRATEGY_MAX_AGE_MINUTES = 30
RESEARCH_MAX_AGE_HOURS = 24


def parse_timestamp(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(
                value.strip().replace("Z", "+00:00")
            )
        except ValueError:
            return None
    else:
        return None

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def check_freshness(
    timestamp: Any,
    max_age: timedelta,
    now: datetime,
) -> tuple[bool, str | None]:
    parsed = parse_timestamp(timestamp)

    if parsed is None:
        return False, "Missing or invalid timestamp"

    age = now - parsed

    if age < timedelta(minutes=-5):
        return False, "Timestamp is unexpectedly in the future"

    if age > max_age:
        return False, f"Report is stale: age is {age}"

    return True, None


def get_technical_timestamp(report: dict) -> Any:
    timestamp = report.get("analyzed_at")

    if timestamp:
        return timestamp

    technical = report.get("technical_analysis")

    if isinstance(technical, dict):
        return technical.get("analyzed_at")

    return None


def get_strategy_timestamp(signal: dict) -> Any:
    return signal.get("timestamp")


def get_news_status(report: dict) -> str:
    status = report.get("status")

    if not isinstance(status, str):
        status = report.get("pipeline_status")

    if isinstance(status, dict):
        status = status.get("status")

    if not isinstance(status, str):
        return "unavailable"

    return status.strip().lower()


def validate_technical_report(
    report: dict,
    symbol: str,
    now: datetime,
) -> ReportValidationResult:
    errors = []
    warnings = []

    if not isinstance(report, dict) or not report:
        return ReportValidationResult(
            agent="technical",
            is_valid=False,
            status="missing",
            errors=["Technical report is missing or invalid"],
        )

    report_status = str(report.get("status", "")).strip().lower()

    if report_status != "ok":
        errors.append(
            f"Technical report status is not usable: "
            f"{report_status or 'missing'}"
        )

    report_symbol = report.get("symbol")

    if not report_symbol:
        errors.append("Technical report symbol is missing")
    elif str(report_symbol).upper() != symbol.upper():
        errors.append(
            "Technical report symbol does not match requested symbol"
        )

    timestamp = get_technical_timestamp(report)

    is_fresh, freshness_error = check_freshness(
        timestamp,
        timedelta(minutes=TECHNICAL_MAX_AGE_MINUTES),
        now,
    )

    if not is_fresh:
        errors.append(freshness_error)

    technical = report.get("technical_analysis")

    if not isinstance(technical, dict):
        errors.append("Technical analysis data is missing")
    elif technical.get("status") != "ok":
        errors.append(
            "Technical analysis status is not usable: "
            f"{technical.get('status') or 'missing'}"
        )

    latest_candle = report.get("latest_candle_timestamp")

    if not latest_candle and isinstance(technical, dict):
        latest_candle = technical.get("latest_candle_timestamp")

    if not latest_candle:
        warnings.append("Latest candle timestamp is unavailable")

    if errors:
        status = "stale" if not is_fresh else "invalid"

        return ReportValidationResult(
            agent="technical",
            is_valid=False,
            status=status,
            errors=errors,
            warnings=warnings,
        )

    return ReportValidationResult(
        agent="technical",
        is_valid=True,
        status="available",
        warnings=warnings,
    )


def validate_news_report(report: dict) -> ReportValidationResult:
    errors = []
    warnings = []

    if not isinstance(report, dict) or not report:
        return ReportValidationResult(
            agent="news_sentiment",
            is_valid=False,
            status="missing",
            errors=["News report is missing or invalid"],
        )

    status = get_news_status(report)

    if status not in {"ok", "success", "available", "completed"}:
        errors.append(
            f"News pipeline status is not usable: {status}"
        )

    articles = report.get("articles")

    if not isinstance(articles, list):
        errors.append("News articles field must be a list")
    elif not articles:
        warnings.append("No news articles were returned")

    if errors:
        return ReportValidationResult(
            agent="news_sentiment",
            is_valid=False,
            status="invalid",
            errors=errors,
            warnings=warnings,
        )

    return ReportValidationResult(
        agent="news_sentiment",
        is_valid=True,
        status="available",
        warnings=warnings,
    )


def validate_research_report(
    report: dict,
    symbol: str,
    now: datetime,
) -> ReportValidationResult:
    errors = []
    warnings = []

    if not isinstance(report, dict) or not report:
        return ReportValidationResult(
            agent="small_cap_research",
            is_valid=False,
            status="missing",
            errors=["Research report is missing or invalid"],
        )

    if report.get("agent") != "small_cap_research":
        errors.append("Unexpected research report agent identifier")

    projects = report.get("projects")

    if not isinstance(projects, list):
        errors.append("Research projects field must be a list")
        projects = []

    matching_projects = [
        project
        for project in projects
        if isinstance(project, dict)
        and str(project.get("symbol", "")).upper() == symbol.upper()
    ]

    if not matching_projects:
        warnings.append(
            f"{symbol.upper()} was not found in the research report"
        )

    is_fresh, freshness_error = check_freshness(
        report.get("generated_at"),
        timedelta(hours=RESEARCH_MAX_AGE_HOURS),
        now,
    )

    if not is_fresh:
        errors.append(freshness_error)

    if errors:
        return ReportValidationResult(
            agent="small_cap_research",
            is_valid=False,
            status="stale" if not is_fresh else "invalid",
            errors=errors,
            warnings=warnings,
        )

    return ReportValidationResult(
        agent="small_cap_research",
        is_valid=True,
        status="available",
        warnings=warnings,
    )


def validate_strategy_signal(
    signal: dict,
    symbol: str,
    now: datetime,
) -> ReportValidationResult:
    errors = []

    if not isinstance(signal, dict) or not signal:
        return ReportValidationResult(
            agent="strategy",
            is_valid=False,
            status="missing",
            errors=["Strategy signal is missing or invalid"],
        )

    signal_symbol = signal.get("symbol")

    if not isinstance(signal_symbol, str):
        errors.append("Strategy signal symbol is missing")
    elif signal_symbol.upper() != symbol.upper():
        errors.append(
            "Strategy signal symbol does not match requested symbol"
        )

    direction = signal.get("direction")

    if direction not in {"BUY", "SELL", "HOLD"}:
        errors.append("Strategy signal direction is invalid")

    is_fresh, freshness_error = check_freshness(
        get_strategy_timestamp(signal),
        timedelta(minutes=STRATEGY_MAX_AGE_MINUTES),
        now,
    )

    if not is_fresh:
        errors.append(freshness_error)

    if direction in {"BUY", "SELL"}:
        entry_value = signal.get(
            "entry_price",
            signal.get("entry"),
        )

        values = {
            "entry_price": entry_value,
            "stop_loss": signal.get("stop_loss"),
            "take_profit": signal.get("take_profit"),
        }

        prices = {}

        for field, value in values.items():
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or value <= 0
            ):
                errors.append(
                    f"Strategy signal {field} is missing or invalid"
                )
            else:
                prices[field] = float(value)

        if len(prices) == 3:
            entry = prices["entry_price"]
            stop_loss = prices["stop_loss"]
            take_profit = prices["take_profit"]

            if direction == "BUY":
                if stop_loss >= entry:
                    errors.append(
                        "BUY stop_loss must be below entry_price"
                    )

                if take_profit <= entry:
                    errors.append(
                        "BUY take_profit must be above entry_price"
                    )

            if direction == "SELL":
                if stop_loss <= entry:
                    errors.append(
                        "SELL stop_loss must be above entry_price"
                    )

                if take_profit >= entry:
                    errors.append(
                        "SELL take_profit must be below entry_price"
                    )

    if errors:
        return ReportValidationResult(
            agent="strategy",
            is_valid=False,
            status="stale" if not is_fresh else "invalid",
            errors=errors,
        )

    return ReportValidationResult(
        agent="strategy",
        is_valid=True,
        status="available",
    )


def validate_reports(
    data: HeadOfDeskInput | dict,
    now: datetime | None = None,
) -> list[ReportValidationResult]:
    if now is None:
        now = datetime.now(timezone.utc)

    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    now = now.astimezone(timezone.utc)

    if isinstance(data, dict):
        data = HeadOfDeskInput.model_validate(data)

    symbol = data.symbol.upper()

    return [
        validate_technical_report(
            data.technical_report,
            symbol,
            now,
        ),
        validate_news_report(data.news_report),
        validate_research_report(
            data.research_report,
            symbol,
            now,
        ),
        validate_strategy_signal(
            data.strategy_signal,
            symbol,
            now,
        ),
    ]
