from decimal import Decimal

from app.core.database import SessionLocal
from app.models.exchange_account import ExchangeAccount
from app.models.risk_settings import RiskSettings


def create_paper_account():
    db = SessionLocal()

    try:
        existing = (
            db.query(ExchangeAccount)
            .filter(
                ExchangeAccount.account_name == "Trial Paper Account",
                ExchangeAccount.environment == "paper",
            )
            .first()
        )

        if existing:
            print("Paper account already exists.")
            print(f"Account ID: {existing.id}")
            print(f"Balance: {existing.paper_balance} USDT")
            return

        account = ExchangeAccount(
            exchange_name="binance",
            account_name="Trial Paper Account",
            environment="paper",
            quote_currency="USDT",
            paper_balance=Decimal("10000"),
            is_active=True,
        )

        db.add(account)
        db.flush()

        risk_settings = RiskSettings(
            exchange_account_id=account.id,
            risk_per_trade_pct=Decimal("1"),
            max_coin_exposure_pct=Decimal("10"),
            max_account_exposure_pct=Decimal("50"),
            max_open_positions=5,
            max_daily_loss_pct=Decimal("3"),
            max_drawdown_pct=Decimal("10"),
            is_enabled=True,
        )

        db.add(risk_settings)
        db.commit()

        print("\nPaper account created successfully!")
        print(f"Account ID: {account.id}")
        print(f"Exchange: {account.exchange_name}")
        print(f"Balance: {account.paper_balance} USDT")
        print("Environment: PAPER")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    create_paper_account()