def create_proposal(
    db_session,
    paper_account,
    proposal_id="RISK-TEST-001",
):
    proposal = TradeProposal(
        proposal_id=proposal_id,
        symbol="ETH/USDT",
        timeframe="1h",
        decision="BUY",
        entry_price=100,
        stop_loss=89,
        take_profit=122,
        strategy_id="trial_ema_strategy",
        agreement_score=75,
    )

    return persist_trade_proposal(
        db_session,
        proposal,
        paper_account.id,
    )