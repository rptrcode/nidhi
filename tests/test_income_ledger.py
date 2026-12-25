"""Verify income posting, editing, and atomic account balance changes."""

from pathlib import Path

import pytest

from app.core.database import connect
from app.core.exceptions import ConflictError
from app.modules.accounts.dependencies import balances_for_transaction
from app.modules.accounts import confirmed_sms_match, initialize_schema as initialize_accounts
from app.modules.transactions.repository import SQLiteExpenseRepository, initialize_schema
from app.modules.transactions.service import ExpenseService


def _repository(path: Path) -> SQLiteExpenseRepository:
    return SQLiteExpenseRepository(path, balances_for_transaction, confirmed_sms_match)


def test_income_and_edits_reconcile_bank_balance(tmp_path: Path) -> None:
    database = tmp_path / "income.db"
    initialize_accounts(database)
    initialize_schema(database)
    with connect(database) as connection:
        bank = connection.execute(
            "INSERT INTO accounts (name, balance_paise) VALUES ('Salary bank', 100000) RETURNING id",
        ).fetchone()["id"]
        card = connection.execute(
            "INSERT INTO accounts (name, balance_paise, account_type, credit_limit_paise, payment_due_day) "
            "VALUES ('Card', 0, 'credit_card', 500000, 15) RETURNING id",
        ).fetchone()["id"]
    repository = _repository(database)

    income = repository.record_income(bank, "Salary", 3_260_500)
    assert income.description == "Salary"
    with connect(database) as connection:
        assert connection.execute("SELECT balance_paise FROM accounts WHERE id = ?", (bank,)).fetchone()[0] == 3_360_500

    updated_income = repository.update_income(income.id, "Salary · Cisco", 3_000_000)
    assert updated_income.description == "Salary · Cisco"
    with connect(database) as connection:
        assert connection.execute("SELECT balance_paise FROM accounts WHERE id = ?", (bank,)).fetchone()[0] == 3_100_000

    expense = repository.record(bank, "Groceries", 50_000)
    edited_expense = repository.update_expense(expense.id, "Groceries and fuel", 30_000)
    assert edited_expense.amount_paise == 30_000
    with connect(database) as connection:
        assert connection.execute("SELECT balance_paise FROM accounts WHERE id = ?", (bank,)).fetchone()[0] == 3_070_000

    with pytest.raises(ConflictError, match="Income can only be added"):
        repository.record_income(card, "Invalid income", 100)
    with connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM incomes").fetchone()[0] == 1


def test_income_sms_receipt_is_idempotent_and_keeps_transaction_day(tmp_path: Path) -> None:
    database = tmp_path / "income-sms.db"
    initialize_accounts(database)
    initialize_schema(database)
    with connect(database) as connection:
        bank = connection.execute(
            "INSERT INTO accounts (name, balance_paise) VALUES ('HDFC', 1000) RETURNING id",
        ).fetchone()["id"]
    repository = _repository(database)

    first = repository.record_income_sms(bank, "Salary", 3_260_500, "f" * 64, "2026-12-24")
    retry = repository.record_income_sms(bank, "Salary", 3_260_500, "f" * 64, "2026-12-24")

    assert first.id == retry.id
    assert first.recorded_at.startswith("2026-12-24")
    assert len(repository.list_incomes()) == 1
    with connect(database) as connection:
        assert connection.execute("SELECT balance_paise FROM accounts WHERE id = ?", (bank,)).fetchone()[0] == 3_261_500


def test_hdfc_salary_sms_preview_and_commit_credit_the_matched_bank(tmp_path: Path) -> None:
    database = tmp_path / "salary-sms.db"
    initialize_accounts(database)
    initialize_schema(database)
    from app.modules.accounts.repository import SQLiteAccountRepository

    account = SQLiteAccountRepository(database).create("Salary HDFC", 100_000, "8279", "bank")
    service = ExpenseService(_repository(database), lambda suffix, bank, kind: (account.id, 1))
    message = (
        "Update! INR 3,26,050.00 deposited in HDFC Bank A/c XX8279 on 24-DEC-26 "
        "for NEFT Cr-CHAS0INBX01-Salary for DEC 2026 CISCO SYSTEMS (INDIA) PRIVATE "
        "-Puttaraju Rangaramaiah-CHASH00069702982.Avl bal INR 3,29,511.86."
    )

    preview = service.preview_sms(message)
    saved = service.record_sms(message, account.id)
    replay = service.record_sms(message, account.id)

    assert preview.transaction_type == "income"
    assert preview.suggested_account_id == account.id
    assert preview.amount_paise == 32_605_000
    assert saved.id == replay.id
    assert saved.recorded_at.startswith("2026-12-24")
    with connect(database) as connection:
        assert connection.execute("SELECT balance_paise FROM accounts WHERE id = ?", (account.id,)).fetchone()[0] == 32_705_000


