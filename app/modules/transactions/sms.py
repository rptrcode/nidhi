"""Recognize supported bank debit alerts for manual review."""

import re
from datetime import datetime

from app.core.exceptions import ConflictError

from .models import BankSmsPreview

_AMOUNT = (
    r"(?:Rs\.?|INR|₹)\s*"
    r"(?P<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)"
    r"(?:\.[0-9]{1,2})?)(?!\w|,|\.[0-9])"
)
_ACCOUNT = r"(?:a/c|acct|account)\s*(?:no\.?\s*)?[x*]+(?P<suffix>[0-9]{4})\b"
_BANK_DEBIT_PATTERNS = (
    re.compile(rf"^{_AMOUNT}\s+debited\s+from\s+(?:your\s+)?{_ACCOUNT}", re.I),
    re.compile(rf"^(?:[a-z][a-z .-]*?\s+)?{_ACCOUNT}\s*[-:]?\s+debited\s+(?:for\s+|by\s+|with\s+)?{_AMOUNT}", re.I),
)
_CARD_PATTERN = re.compile(
    r"Spent\s+(?:INR|Rs\.?|₹)\s*(?P<amount>[0-9,]+(?:\.[0-9]{1,2})?)"
    r".*?(?:using\s+(?P<bank>Axis|HDFC)\s+Bank\s+Credit\s+Card\s+no\.\s*[x*]+|"
    r"on\s+your\s+(?P<issuer>SBI)\s+Credit\s+Card\s+ending\s+)\s*(?P<suffix>[0-9]{4})",
    re.I | re.S,
)
_SBI_CARD_PATTERN = re.compile(
    r"(?:Rs\.?|INR|₹)\s*(?P<amount>[0-9,]+(?:\.[0-9]{1,2})?)\s+spent\s+on\s+your\s+"
    r"(?P<issuer>SBI)\s+Credit\s+Card\s+ending\s+(?P<suffix>[0-9]{4})",
    re.I,
)
_NEW_BANK_PATTERN = re.compile(
    r"\bSent\s+(?:INR|Rs\.?|₹)\s*(?P<amount>[0-9,]+(?:\.[0-9]{1,2})?)"
    r".*?From\s+(?P<bank>HDFC|Axis)\s+Bank\s+A/C\s*[x*]+(?P<suffix>[0-9]{4})",
    re.I | re.S,
)
_INCOME_PATTERN = re.compile(
    rf"(?:Update!\s*)?{_AMOUNT}\s+deposited\s+in\s+(?P<bank>HDFC)\s+Bank\s+"
    r"(?:A/c|Acct|Account)\s*[x*]+(?P<suffix>[0-9]{4})\s+on\s+"
    r"(?P<date>[0-9]{2}-[A-Za-z]{3}-[0-9]{2})\s+for\s+",
    re.I,
)
_RTGS_OUTGOING_PATTERN = re.compile(
    r"\bRTGS\s+Money\s+Deposited\s*\\?~\s*(?:INR|Rs\.?|₹)\s*"
    r"(?P<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)"
    r"\s*\\?~\s*To\s+(?P<description>.*?)\s*\\?~\s*Txn\s+No:\s*[^~]+"
    r"\s*\\?~\s*On\s+(?P<date>[0-9]{2}-[0-9]{2}-[0-9]{4})",
    re.I,
)
_ATM_WITHDRAWAL_PATTERN = re.compile(
    rf"^{_AMOUNT}\s+withdrawn\s+via\s+ATM\s+from\s+(?:a/c|acct|account)\s*"
    r"[x*]+(?P<suffix>[0-9]{4})\b",
    re.I,
)
_UNSUPPORTED = re.compile(r"\b(?:credit card|wallet|atm|withdrawal|reversal|reversed|refund|will be debited)\b", re.I)


def preview_bank_debit(message: str) -> BankSmsPreview:
    """Extract supported bank debit, card purchase, or bank credit details."""
    outgoing = _RTGS_OUTGOING_PATTERN.search(message)
    if outgoing:
        amount = _to_paise(outgoing["amount"])
        try:
            transaction_date = datetime.strptime(outgoing["date"], "%d-%m-%Y").date().isoformat()
        except ValueError as error:
            raise ConflictError("The alert date is invalid.") from error
        return BankSmsPreview(
            amount, "", "bank", "HDFC", transaction_type="expense",
            description=outgoing["description"].strip()[:120], transaction_date=transaction_date,
        )
    income = _INCOME_PATTERN.search(message)
    if income:
        amount = _to_paise(income["amount"])
        try:
            transaction_date = datetime.strptime(income["date"].title(), "%d-%b-%y").date().isoformat()
        except ValueError as error:
            raise ConflictError("The alert date is invalid.") from error
        description = "Bank income"
        credit_detail = re.search(
            r"(?:NEFT\s+Cr-[A-Z0-9]+-)?(?P<detail>.+?)-[A-Za-z][^-]*-[A-Z]{4}[A-Z0-9]+",
            message[income.end():], re.I,
        )
        if credit_detail:
            description = credit_detail["detail"].strip()
        return BankSmsPreview(
            amount, income["suffix"], "bank", income["bank"].upper(),
            transaction_type="income", description=description[:120], transaction_date=transaction_date,
        )
    atm = _ATM_WITHDRAWAL_PATTERN.search(message)
    if atm:
        return BankSmsPreview(
            _to_paise(atm["amount"]), atm["suffix"], "bank", description="ATM cash withdrawal",
        )
    card = _CARD_PATTERN.search(message) or _SBI_CARD_PATTERN.search(message)
    match = card or _NEW_BANK_PATTERN.search(message)
    if match:
        amount = _to_paise(match["amount"])
        issuer = match.groupdict().get("bank") or match.groupdict().get("issuer")
        bank = {"axis": "AXIS", "hdfc": "HDFC", "sbi": "SBI"}.get((issuer or "").casefold())
        return BankSmsPreview(amount, match["suffix"], "credit_card" if card else "bank", bank)
    if len(re.findall(r"\bdebited\b", message, re.I)) == 1 and not _UNSUPPORTED.search(message):
        for pattern in _BANK_DEBIT_PATTERNS:
            match = pattern.search(message)
            if match:
                amount = _to_paise(match["amount"])
                if 0 < amount <= 2**63 - 1:
                    return BankSmsPreview(amount, match["suffix"])
    raise ConflictError("Paste a supported bank or credit-card alert with a masked account number.")


def _to_paise(value: str) -> int:
    rupees, _, fraction = value.replace(",", "").partition(".")
    amount = int(rupees) * 100 + int(fraction.ljust(2, "0"))
    if amount <= 0 or amount > 2**63 - 1:
        raise ConflictError("Alert amount is outside the supported range.")
    return amount
