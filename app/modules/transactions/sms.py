"""Recognize supported bank debit alerts for manual review."""

import re

from app.core.exceptions import ConflictError

from .models import BankSmsPreview

_AMOUNT = (
    r"(?:Rs\.?|INR|₹)\s*"
    r"(?P<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)"
    r"(?:\.[0-9]{1,2})?)(?!\w|,|\.[0-9])"
)
_ACCOUNT = r"(?:a/c|acct|account)\s*(?:no\.?\s*)?[x*]+(?P<suffix>[0-9]{4})\b"
_DEBIT_PATTERNS = (
    re.compile(rf"^{_AMOUNT}\s+debited\s+from\s+(?:your\s+)?{_ACCOUNT}", re.I),
    re.compile(rf"^(?:[a-z][a-z .-]*?\s+)?{_ACCOUNT}\s*[-:]?\s+debited\s+(?:for\s+|by\s+|with\s+)?{_AMOUNT}", re.I),
)
_UNSUPPORTED = re.compile(r"\b(?:credit card|wallet|atm|withdrawal|reversal|reversed|refund|will be debited)\b", re.I)


def preview_bank_debit(message: str) -> BankSmsPreview:
    """Extract paise and the masked suffix from a supported bank debit."""
    if len(re.findall(r"\bdebited\b", message, re.I)) == 1 and not _UNSUPPORTED.search(message):
        for pattern in _DEBIT_PATTERNS:
            match = pattern.search(message)
            if match:
                rupees, _, fraction = match["amount"].replace(",", "").partition(".")
                amount = int(rupees) * 100 + int(fraction.ljust(2, "0"))
                if 0 < amount <= 2**63 - 1:
                    return BankSmsPreview(amount, match["suffix"])
    raise ConflictError("Paste a supported bank debit alert with a masked account number.")
