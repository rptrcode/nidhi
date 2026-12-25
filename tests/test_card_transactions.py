"""Focused atomicity checks for card purchases and payments."""

from pathlib import Path

import pytest

from app.core.exceptions import ConflictError
from app.modules.accounts import balances_for_transaction, confirmed_sms_match
from app.modules.accounts.repository import SQLiteAccountRepository, initialize_schema as init_accounts
from app.modules.transactions.repository import SQLiteExpenseRepository, initialize_schema as init_transactions


def setup_ledger(path: Path) -> tuple[SQLiteExpenseRepository, SQLiteAccountRepository]:
    init_accounts(path)
    init_transactions(path)
    accounts = SQLiteAccountRepository(path)
    accounts.create("Bank", 100_000)
    accounts.create("Card", 20_000, account_type="credit_card", credit_limit_paise=50_000, payment_due_day=12)
    ledger = SQLiteExpenseRepository(path, balances_for_transaction, confirmed_sms_match)
    return ledger, accounts


def test_card_purchase_increases_outstanding_and_enforces_limit(tmp_path: Path) -> None:
    ledger, accounts = setup_ledger(tmp_path / "card.db")
    purchase = ledger.record(2, "Card purchase", 10_000)
    assert purchase.account_id == 2
    assert accounts.list_accounts()[1].balance_paise == 30_000

    with pytest.raises(ConflictError):
        ledger.record(2, "Over limit", 20_001)
    assert accounts.list_accounts()[1].balance_paise == 30_000
    assert len(ledger.list_expenses()) == 1


def test_payment_updates_both_balances_atomically(tmp_path: Path) -> None:
    ledger, accounts = setup_ledger(tmp_path / "payment.db")
    payment = ledger.pay_card(1, 2, 12_000)
    assert (payment.source_account_id, payment.card_account_id, payment.amount_paise) == (1, 2, 12_000)
    assert [account.balance_paise for account in accounts.list_accounts()] == [88_000, 8_000]

    with pytest.raises(ConflictError):
        ledger.pay_card(1, 2, 8_001)
    assert [account.balance_paise for account in accounts.list_accounts()] == [88_000, 8_000]


def test_payment_rejects_wrong_account_types_without_changes(tmp_path: Path) -> None:
    ledger, accounts = setup_ledger(tmp_path / "types.db")
    with pytest.raises(ConflictError):
        ledger.pay_card(2, 1, 1_000)
    assert [account.balance_paise for account in accounts.list_accounts()] == [100_000, 20_000]
