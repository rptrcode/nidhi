"""Unit tests for the Indian Bank / Card / UPI / Wallet SMS parser."""

from __future__ import annotations

from backend.sms_parser import parse_single_sms, parse_sms_batch


ACCOUNTS = [
    {"id": 1, "name": "HDFC Savings", "account_type": "bank", "institution": "HDFC Bank", "last4": "4521"},
    {"id": 2, "name": "SBI Salary", "account_type": "bank", "institution": "State Bank of India", "last4": "8810"},
    {"id": 3, "name": "HDFC Millennia Card", "account_type": "credit_card", "institution": "HDFC Bank", "last4": "9012"},
    {"id": 4, "name": "ICICI Amazon Pay Card", "account_type": "credit_card", "institution": "ICICI Bank", "last4": "3344"},
    {"id": 5, "name": "Cash in Hand", "account_type": "cash", "institution": "Cash", "last4": ""},
    {"id": 6, "name": "Amazon Pay", "account_type": "wallet", "institution": "Amazon", "last4": ""},
    {"id": 7, "name": "Flipkart SuperMoney", "account_type": "wallet", "institution": "Flipkart", "last4": ""},
]


def test_hdfc_credit_card_fuel_sms():
    sms = "Spent Rs.2,450.00 on HDFC Bank Credit Card XX9012 at INDIANOIL PETROL PUMP on 14-Dec-26. Avl Lmt: Rs.1,72,550."
    res = parse_single_sms(sms, ACCOUNTS)
    assert res["parsed"] is True
    assert res["amount"] == 2450.0
    assert res["tx_type"] == "expense"
    assert res["tx_date"] == "2026-12-14"
    assert res["account_id"] == 3
    assert res["confidence"] == "high"
    assert res["category"] == "Fuel"
    assert "Car/Bike" in res["tags"]


def test_hdfc_upi_electricity_bill_sms():
    sms = "Rs.1,890.00 debited from A/c XX4521 on 14-Dec-26 to BESCOM via UPI Ref 634891230122. Avl Bal Rs.98,110."
    res = parse_single_sms(sms, ACCOUNTS)
    assert res["amount"] == 1890.0
    assert res["tx_type"] == "expense"
    assert res["account_id"] == 1
    assert res["payment_mode"] == "UPI"
    assert res["category"] == "Electricity"
    assert res["reference_id"] == "634891230122"


def test_sbi_salary_credit_sms():
    sms = "Dear SBI User, your A/c X8810-credited by Rs.1,25,000.00 on 01Dec26 transfer from SALARY NEFT Ref 9023112233."
    res = parse_single_sms(sms, ACCOUNTS)
    assert res["amount"] == 125000.0
    assert res["tx_type"] == "income"
    assert res["account_id"] == 2
    assert res["tx_date"] == "2026-12-01"
    assert res["category"] == "Salary"


def test_icici_debit_with_merchant_credited_phrase():
    # Indian ICICI UPI SMS says "Acct debited ...; SWIGGY credited" -> MUST parse as expense, not income!
    sms = "ICICI Bank Acct XX3344 debited for Rs 1,420.00 on 12-Dec-26; SWIGGY credited. UPI Ref 634512398711."
    res = parse_single_sms(sms, ACCOUNTS)
    assert res["amount"] == 1420.0
    assert res["tx_type"] == "expense"
    assert res["category"] == "Dining"


def test_amazon_pay_and_flipkart_wallet_sms():
    s1 = "Rs.499.00 paid using Amazon Pay balance at KINDLE BOOKS on 14-Dec-26."
    r1 = parse_single_sms(s1, ACCOUNTS)
    assert r1["amount"] == 499.0
    assert r1["account_id"] == 6
    assert r1["category"] == "Books"

    s2 = "Rs.1,250.00 debited from Flipkart SuperMoney wallet at FLIPKART on 13-Dec-26."
    r2 = parse_single_sms(s2, ACCOUNTS)
    assert r2["amount"] == 1250.0
    assert r2["account_id"] == 7
    assert r2["category"] == "Shopping"


def test_atm_withdrawal_maps_to_cash_transfer():
    sms = "Withdrawn Rs.5,000.00 from A/c XX4521 at HDFC ATM on 11-Dec-26. Avl Bal: Rs.93,110."
    res = parse_single_sms(sms, ACCOUNTS)
    assert res["amount"] == 5000.0
    assert res["tx_type"] == "transfer"
    assert res["account_id"] == 1
    assert res["to_account_id"] == 5


def test_multi_sms_batch_paste():
    blob = """
Spent Rs.1,299.00 on ICICI Bank Credit Card ending 3344 at BOOKMYSHOW on 13-Dec-26.

Rs.920.00 debited from A/c XX4521 on 12-Dec-26 to GAIL GAS via UPI.
"""
    items = parse_sms_batch(blob, ACCOUNTS)
    assert len(items) == 2
    assert items[0]["account_id"] == 4
    assert items[0]["category"] == "Entertainment"
    assert items[1]["account_id"] == 1
    assert items[1]["category"] == "Gas"
