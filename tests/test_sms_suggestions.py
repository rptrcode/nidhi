"""Regression checks for bank and credit-card SMS suggestions."""

from app.modules.transactions.sms import preview_bank_debit
from app.modules.accounts.repository import SQLiteAccountRepository, initialize_schema
from app.modules.accounts.service import AccountService
from app.modules.transactions.service import ExpenseService


def test_hdfc_bank_sms_preview_extracts_suffix_and_kind():
    preview = preview_bank_debit(
        "Bank: Sent Rs.7595.00\nFrom HDFC Bank A/C *8279\nTo M S VIDHATRI MOTORS PRIVA\n"
        "On 24/12/26\nRef 160603455950\nNot You? Call 18002586161"
    )
    assert preview.amount_paise == 759_500
    assert preview.account_suffix == "8279"
    assert preview.account_type == "bank"
    assert preview.bank == "HDFC"


def test_hdfc_salary_credit_sms_extracts_income_fields():
    preview = preview_bank_debit(
        "Update! INR 3,26,050.00 deposited in HDFC Bank A/c XX8279 on 24-DEC-26 "
        "for NEFT Cr-CHAS0INBX01-Salary for DEC 2026 CISCO SYSTEMS (INDIA) PRIVATE "
        "-Puttaraju Rangaramaiah-CHASH00069702982.Avl bal INR 3,29,511.86."
    )
    assert preview.amount_paise == 32_605_000
    assert preview.account_suffix == "8279"
    assert preview.bank == "HDFC"
    assert preview.transaction_type == "income"
    assert preview.transaction_date == "2026-12-24"
    assert preview.description == "Salary for DEC 2026 CISCO SYSTEMS (INDIA) PRIVATE"


def test_hdfc_neft_credit_sms_extracts_incoming_bank_deposit():
    preview = preview_bank_debit(
        "Update! INR 28,707.85 deposited in HDFC Bank A/c XX8279 on 22-JUL-25 "
        "for NEFT Cr-CITI0100000-RTGS FTU PAYLINK P32 TRANSIT AC-PUTTARAJU "
        "RANGARAMAIAH-CITIN52025072296734638.Avl bal INR 47,023.22. "
        "Cheque deposits in A/C are subject to clearing"
    )
    assert preview.amount_paise == 2_870_785
    assert preview.account_suffix == "8279"
    assert preview.bank == "HDFC"
    assert preview.transaction_type == "income"
    assert preview.transaction_date == "2025-07-22"
    assert preview.description == "RTGS FTU PAYLINK P32 TRANSIT AC"


def test_hdfc_rtgs_payment_is_an_outgoing_expense_without_suffix_match():
    preview = preview_bank_debit(
        r"RTGS Money Deposited\~INR 9,95,212.00\~To VIDHATRI MOTORS PRIVATE LIMITED"
        r"\~Txn No: HDFCR52026050755031727\~On 07-05-2026 at 12:05:55\~-HDFC Bank"
    )
    assert preview.amount_paise == 99_521_200
    assert preview.account_suffix == ""
    assert preview.bank == "HDFC"
    assert preview.transaction_type == "expense"
    assert preview.transaction_date == "2026-05-07"
    assert preview.description == "VIDHATRI MOTORS PRIVATE LIMITED"


def test_citi_atm_withdrawal_is_an_outgoing_bank_expense():
    preview = preview_bank_debit(
        r"Rs.10000 withdrawn via ATM from a/c XX5804. The balance is now Rs.17676.41. "
        r"NonCiti ATM usage this month: Metro 8, NonMetro 0."
    )
    assert preview.amount_paise == 1_000_000
    assert preview.account_suffix == "5804"
    assert preview.transaction_type == "expense"
    assert preview.description == "ATM cash withdrawal"


def test_balance_snapshot_is_not_an_expense_or_income():
    import pytest

    from app.core.exceptions import ConflictError

    with pytest.raises(ConflictError):
        preview_bank_debit(
            "As on 19-MAY-2022, balance in your Citibank account No. XXXXXX5804 "
            "is Rs 64061.17. You can withdraw upto Rs 64061.17."
        )


def test_inter_account_imps_is_not_misclassified_as_expense():
    import pytest

    from app.core.exceptions import ConflictError

    with pytest.raises(ConflictError):
        preview_bank_debit(
            "Your a/c no.XXXXXX5804 is debited for Rs.40000.00 on 18-04-22 "
            "and a/c XXXXXXXXXXX279 credited (IMPS Ref no 210818887670). - Citi"
        )


def test_bank_prefix_before_sent_is_accepted():
    preview = preview_bank_debit("Bank: Sent Rs.7595.00\nFrom HDFC Bank A/C *8279\nTo merchant")
    assert preview.amount_paise == 759_500


def test_axis_card_sms_preview_extracts_suffix_and_kind():
    preview = preview_bank_debit(
        "Spent INR 220 using Axis Bank Credit Card no. XX7131 on 23-12-26 19:09:54 IST at "
        "SRI GANAPAT. Avl limit: INR 572642.14. Not you? SMS BLOCK 7131"
    )
    assert preview.amount_paise == 22_000
    assert preview.account_suffix == "7131"
    assert preview.account_type == "credit_card"
    assert preview.bank == "AXIS"


def test_axis_card_sms_block_digits_do_not_replace_card_suffix():
    preview = preview_bank_debit(
        "Spent INR 220 using Axis Bank Credit Card no. XX7132 on 23-12-26 "
        "at SRI GANAPAT. Avl limit INR 572642.14. SMS BLOCK 7131 to +919951860002."
    )
    assert preview.account_suffix == "7132"


def test_preview_marks_missing_saved_card_for_new_account_suggestion():
    message = "Spent INR 220 using Axis Bank Credit Card no. XX7132. SMS BLOCK 7131."
    service = ExpenseService(object(), lambda suffix, bank, account_type: (None, 0))
    preview = service.preview_sms(message)
    assert preview.account_suffix == "7132"
    assert preview.suggested_account_id is None
    assert preview.account_match_count == 0


def test_unique_sms_suggestion_filters_by_account_type(tmp_path):
    database = tmp_path / "accounts.db"
    initialize_schema(database)
    repository = SQLiteAccountRepository(database)
    bank = repository.create("HDFC bank", 0, "7131", "bank")
    card = repository.create("Axis card", 0, "7131", "credit_card", 100_000, 12)

    assert repository.sms_matches("7131", "AXIS", "credit_card") == [card.id]
    assert repository.sms_matches("7131", "HDFC", "bank") == [bank.id]
    matcher = AccountService(repository)
    assert matcher.sms_match_status("7132", "AXIS", "credit_card") == (None, 0)
