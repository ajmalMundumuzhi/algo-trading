
from typing import Any

from app.agents.head_of_desk.schemas import AgentAgreement


DIRECTIONS = {"BUY", "SELL", "HOLD"}

BULLISH_TERMS = {
    "bullish",
    "uptrend",
    "up",
    "positive",
    "golden_cross",
    "bullish_crossover",
}

BEARISH_TERMS = {
    "bearish",
    "downtrend",
    "down",
    "negative",
    "death_cross",
    "bearish_crossover",
}

POSITIVE_SENTIMENTS = {"positive", "bullish"}
NEGATIVE_SENTIMENTS = {"negative", "bearish"}

CRITICAL_SEVERITIES = {"critical"}

CRITICAL_RESEARCH_FLAGS = {
    "honeypot",
    "malicious_contract",
    "critical_security_risk",
    "confirmed_exploit",
    "confirmed_hack",
}


def normalize_direction(value: Any) -> str | None:
    if not isinstance(value, str):
        return None

    normalized = value.strip().lower().replace(" ", "_")

    if normalized in BULLISH_TERMS:
        return "BUY"

    if normalized in BEARISH_TERMS:
        return "SELL"

    if normalized.upper() in DIRECTIONS:
        return normalized.upper()

    return None


def get_technical_data(report: dict) -> dict:
    technical = report.get("technical_analysis")

    if isinstance(technical, dict):
        return technical

    return report


def extract_nested_direction(
    value: Any,
    key: str,
) -> str | None:
    if isinstance(value, dict):
        value = value.get(key)

    return normalize_direction(value)


def extract_technical_direction(report: dict) -> str | None:
    if not isinstance(report, dict):
        return None

    technical = get_technical_data(report)

    trend_direction = extract_nested_direction(
        technical.get("trend"),
        "trend",
    )

    crossover_direction = extract_nested_direction(
        technical.get("crossover"),
        "crossover",
    )

    for direction in (crossover_direction, trend_direction):
        if direction in {"BUY", "SELL"}:
            return direction

    for field in (
        "trend_direction",
        "market_trend",
        "signal",
        "overall_signal",
    ):
        direction = normalize_direction(technical.get(field))

        if direction in {"BUY", "SELL"}:
            return direction

    return None


def article_affects_symbol(article: dict, symbol: str) -> bool:
    affected_coins = article.get("affected_coins")

    if not isinstance(affected_coins, list):
        return False

    requested = symbol.strip().upper()

    requested_base = requested.split("/")[0].split("-")[0]

    for coin in affected_coins:
        if not isinstance(coin, dict):
            continue

        article_symbol = str(coin.get("symbol", "")).strip().upper()

        if not article_symbol:
            continue

        article_base = (
            article_symbol.split("/")[0].split("-")[0]
        )

        if (
            article_symbol == requested
            or article_base == requested_base
        ):
            return True

    return False


def get_relevant_articles(
    report: dict,
    symbol: str,
) -> list[dict]:
    if not isinstance(report, dict):
        return []

    articles = report.get("articles")

    if not isinstance(articles, list):
        return []

    return [
        article
        for article in articles
        if isinstance(article, dict)
        and article_affects_symbol(article, symbol)
    ]


def extract_article_severity(article: dict) -> str | None:
    severity = article.get("severity")

    if isinstance(severity, dict):
        severity = severity.get("severity")

    if isinstance(severity, str):
        return severity.strip().lower()

    return None


def extract_article_sentiment(article: dict) -> str | None:
    sentiment = article.get("sentiment")

    if isinstance(sentiment, dict):
        sentiment = sentiment.get("sentiment")

    if isinstance(sentiment, str):
        return sentiment.strip().lower()

    return None


def extract_news_sentiment(
    report: dict,
    symbol: str,
) -> str | None:
    articles = get_relevant_articles(report, symbol)

    positive = 0
    negative = 0

    for article in articles:
        sentiment = extract_article_sentiment(article)

        if sentiment in POSITIVE_SENTIMENTS:
            positive += 1
        elif sentiment in NEGATIVE_SENTIMENTS:
            negative += 1

    if positive > negative:
        return "BUY"

    if negative > positive:
        return "SELL"

    return None


def has_critical_news(report: dict, symbol: str) -> bool:
    return any(
        extract_article_severity(article) in CRITICAL_SEVERITIES
        for article in get_relevant_articles(report, symbol)
    )


def get_matching_research_project(
    report: dict,
    symbol: str,
) -> dict | None:
    if not isinstance(report, dict):
        return None

    projects = report.get("projects", [])

    if not isinstance(projects, list):
        return None

    for project in projects:
        if not isinstance(project, dict):
            continue

        project_symbol = project.get("symbol")

        if (
            isinstance(project_symbol, str)
            and project_symbol.upper() == symbol.upper()
        ):
            return project

    return None


def extract_research_risks(project: dict | None) -> list[str]:
    if not isinstance(project, dict):
        return []

    risks = []

    identified_risks = project.get("identified_risks", [])

    if isinstance(identified_risks, list):
        for item in identified_risks:
            if isinstance(item, dict):
                category = item.get("category", "research")
                risk = item.get("risk", "Unspecified research risk")
                risks.append(f"{category}: {risk}")
            elif isinstance(item, str):
                risks.append(item)

    evidence = project.get("evidence", {})

    if isinstance(evidence, dict):
        security = evidence.get("security", {})

        if isinstance(security, dict):
            flags = security.get("critical_flags", [])

            if isinstance(flags, list):
                risks.extend(
                    f"Security: {flag}"
                    for flag in flags
                )

    return list(dict.fromkeys(risks))


def has_critical_research_risk(project: dict | None) -> bool:
    if not isinstance(project, dict):
        return False

    evidence = project.get("evidence", {})

    if not isinstance(evidence, dict):
        return False

    security = evidence.get("security", {})

    if not isinstance(security, dict):
        return False

    flags = security.get("critical_flags", [])

    if not isinstance(flags, list):
        return False

    return any(
        str(flag).strip().lower() in CRITICAL_RESEARCH_FLAGS
        for flag in flags
    )


def evaluate_agreement(
    technical_report: dict,
    news_report: dict,
    research_report: dict,
    strategy_signal: dict,
    symbol: str,
) -> AgentAgreement:
    supporting_agents = []
    conflicting_agents = []
    reasons = []
    risks = []

    strategy_direction = normalize_direction(
        strategy_signal.get("direction")
        if isinstance(strategy_signal, dict)
        else None
    )

    if strategy_direction not in {"BUY", "SELL"}:
        return AgentAgreement(
            decision="HOLD",
            agreement_score=0,
            reasons=[
                "Strategy Bot did not provide a BUY or SELL signal"
            ],
        )

    supporting_agents.append("strategy")
    reasons.append(f"Strategy Bot proposed {strategy_direction}")

    technical_direction = extract_technical_direction(
        technical_report
    )

    if technical_direction == strategy_direction:
        supporting_agents.append("technical")
        reasons.append(
            f"Technical analysis supports {strategy_direction}"
        )
    elif technical_direction:
        conflicting_agents.append("technical")
        reasons.append(
            f"Technical analysis indicates {technical_direction}, "
            f"conflicting with strategy {strategy_direction}"
        )
    else:
        reasons.append(
            "Technical direction could not be determined"
        )

    relevant_articles = get_relevant_articles(
        news_report,
        symbol,
    )

    news_direction = extract_news_sentiment(
        news_report,
        symbol,
    )

    if news_direction == strategy_direction:
        supporting_agents.append("news_sentiment")
        reasons.append(
            f"Symbol-relevant news sentiment supports {strategy_direction}"
        )
    elif news_direction:
        conflicting_agents.append("news_sentiment")
        reasons.append(
            f"Symbol-relevant news sentiment indicates {news_direction}, "
            f"conflicting with strategy {strategy_direction}"
        )
    else:
        reasons.append(
            "No directional sentiment confirmation from "
            "symbol-relevant news"
        )

    if not relevant_articles:
        reasons.append(
            f"No news articles specifically identified {symbol.upper()}"
        )

    research_project = get_matching_research_project(
        research_report,
        symbol,
    )

    if research_project:
        research_risks = extract_research_risks(research_project)
        risks.extend(research_risks)

        if research_risks:
            reasons.append(
                f"Research identified {len(research_risks)} risk(s)"
            )
        else:
            reasons.append(
                "No explicit risks were identified in matching research"
            )
    else:
        reasons.append(
            "No matching small-cap research project was available"
        )

    critical_news = has_critical_news(news_report, symbol)
    critical_research = has_critical_research_risk(
        research_project
    )

    if critical_news:
        risks.append("Critical symbol-relevant news event detected")
        reasons.append(
            "Critical news event detected; trade proposal blocked"
        )

    if critical_research:
        reasons.append(
            "Critical research security flag detected; "
            "trade proposal blocked"
        )

    total_votes = len(supporting_agents) + len(conflicting_agents)

    agreement_score = (
        len(supporting_agents) / total_votes * 100
        if total_votes
        else 0
    )

    if critical_news or critical_research:
        decision = "HOLD"
    elif conflicting_agents:
        decision = "HOLD"
        reasons.append(
            "Conflicting directional evidence detected; "
            "trade proposal blocked"
        )
    elif not technical_direction:
        decision = "HOLD"
        reasons.append(
            "Technical confirmation is unavailable; "
            "trade proposal blocked"
        )
    elif not news_direction:
        decision = "HOLD"
        reasons.append(
            "News sentiment confirmation is unavailable; "
            "trade proposal blocked"
        )
    else:
        decision = strategy_direction

    return AgentAgreement(
        decision=decision,
        agreement_score=round(agreement_score, 2),
        supporting_agents=supporting_agents,
        conflicting_agents=conflicting_agents,
        reasons=reasons,
        risks=risks,
    )
