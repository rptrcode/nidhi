"""Indian Bank, Credit Card, UPI, and Wallet SMS Parser.

Designed as a standalone, deterministic module with a clean JSON contract so that
future Android ports (Kotlin BroadcastReceiver / Capacitor plugin) can post incoming
SMS messages directly to POST /api/sms/parse without rewriting parsing logic.
"""

from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from typing import Any, Optional


# Amount patterns common across Indian SMS alerts (Rs., INR, ₹)
AMOUNT_PATTERNS = [
    re.compile(
        r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
        re.IGNORECASE,
    ),
    re.compile(
        r"([0-9][0-9,]*(?:\.[0-9]{1,2})?)\s*(?:rs\.?|inr)",
        re.IGNORECASE,
    ),
]

# Last-4 digits patterns (A/c XX1234, Card ending 5678, Acct *9012, X8810)
LAST4_PATTERNS = [
    re.compile(
        r"(?:a/c|acct|account|ac|card|credit\s*card|debit\s*card)\s*(?:no\.?|number|ending|ended|xx+|x+|\*)?\s*[:\-]?\s*[xX\*]*(\d{4})\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:xx+|x|\*{1,4})(\d{4})\b", re.IGNORECASE),
    re.compile(r"ending\s*(?:with\s*)?(\d{4})\b", re.IGNORECASE),
]

# Date patterns inside Indian SMS (14-Dec-26, 14/12/2026, 2026-12-14, 14Dec26, 14 Dec 2026)
DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "%Y-%m-%d"),
    (re.compile(r"\b(\d{2})-([A-Za-z]{3})-(\d{4})\b"), "%d-%b-%Y"),
    (re.compile(r"\b(\d{2})-([A-Za-z]{3})-(\d{2})\b"), "%d-%b-%y"),
    (re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3})\s+(\d{4})\b"), "%d %b %Y"),
    (re.compile(r"\b(\d{1,2})([A-Za-z]{3})(\d{2})\b"), "%d%b%y"),
    (re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b"), "%d/%m/%Y"),
    (re.compile(r"\b(\d{2})-(\d{2})-(\d{4})\b"), "%d-%m-%Y"),
    (re.compile(r"\b(\d{2})/(\d{2})/(\d{2})\b"), "%d/%m/%y"),
    (re.compile(r"\b(\d{2})-(\d{2})-(\d{2})\b"), "%d-%m-%y"),
]

# Reference / UTR / Ref no extraction
REF_PATTERN = re.compile(
    r"(?:ref(?:\s*no\.?)?|utr|txn\s*id|upi\s*ref)[:\s#\-]*([A-Za-z0-9]{6,24})",
    re.IGNORECASE,
)

MERCHANT_PATTERNS = [
    re.compile(r"\b(?:at|@)\s+([A-Za-z0-9][A-Za-z0-9 &._/\-]{1,42}?)(?:\s+on\b|\s+via\b|\s+ref\b|\s+avl\b|\s+avbl\b|\s+bal\b|\.|,|$)", re.IGNORECASE),
    re.compile(r"\b(?:to|toward|towards)\s+(?:vpa\s+)?([A-Za-z0-9][A-Za-z0-9@ &._/\-]{1,42}?)(?:\s+on\b|\s+via\b|\s+ref\b|\s+avl\b|\s+from\b|\.|,|$)", re.IGNORECASE),
    re.compile(r"\bon\s+([A-Z][A-Za-z0-9 &._\-]{2,36}?)(?:\s+using\b|\s+with\b|\s+ref\b|\s+avl\b|\.|,|$)"),
    re.compile(r";\s*([A-Za-z0-9][A-Za-z0-9 &._/\-]{1,36}?)\s+credited", re.IGNORECASE),
    re.compile(r"info[:\s]+(?:upi/[a-z]+/)?([A-Za-z0-9 &._\-]{2,36}?)(?:/|\.|,|$)", re.IGNORECASE),
]

BANK_KEYWORDS: dict[str, list[str]] = {
    "hdfc": ["hdfc", "hdfcbk"],
    "sbi": ["sbi", "state bank", "sbin"],
    "icici": ["icici"],
    "axis": ["axis"],
    "kotak": ["kotak"],
    "idfc": ["idfc"],
    "yes": ["yes bank", "yesb"],
    "indusind": ["indusind"],
    "amex": ["amex", "american express"],
    "amazon": ["amazon pay", "amazonpay", "apay"],
    "flipkart": ["flipkart", "supermoney"],
    "paytm": ["paytm"],
    "phonepe": ["phonepe"],
    "fastag": ["fastag", "nhai"],
}

CATEGORY_RULES: list[tuple[list[str], str, list[str]]] = [
    (["indianoil", "indian oil", "hpcl", "bpcl", "bharat petroleum", "shell", "petrol", "diesel", "fuel", "nayara"], "Fuel", ["Fuel", "Car/Bike"]),
    (["fastag", "toll", "service center", "tyre", "auto", "car wash", "mechanic", "hyundai", "maruti", "honda", "royal enfield"], "Car/Bike", ["Car/Bike"]),
    (["bescom", "tata power", "adani electricity", "msedcl", "bses", "tneb", "electricity", "power bill", "cesc"], "Electricity", ["Electricity", "Utility"]),
    (["mahanagar gas", "mgl", "indraprastha gas", "igl", "gail", "indane", "hp gas", "bharatgas", "piped gas", "lpg"], "Gas", ["Gas", "Utility"]),
    (["jiofiber", "airtel", "act fibernet", "broadband", "water bill", "bwssb"], "Utility", ["Utility"]),
    (["bookmyshow", "pvr", "inox", "netflix", "hotstar", "spotify", "prime video", "youtube", "cinema", "movie"], "Entertainment", ["Entertainment"]),
    (["udemy", "coursera", "unacademy", "byju", "school", "college", "tuition", "university", "exam fee"], "Education", ["Education"]),
    (["crossword", "kindle", "audible", "sapna book", "bookstore", "books"], "Books", ["Books", "Education"]),
    (["swiggy", "zomato", "starbucks", "dominos", "mcdonald", "kfc", "cafe", "restaurant", "bakery"], "Dining", ["Dining"]),
    (["bigbasket", "blinkit", "zepto", "instamart", "dmart", "reliance fresh", "more supermarket", "grocery", "sabzi"], "Groceries", ["Groceries"]),
    (["amazon", "flipkart", "myntra", "ajio", "nykaa", "croma", "decathlon", "ikea"], "Shopping", ["Shopping"]),
    (["apollo", "pharmeasy", "1mg", "medplus", "hospital", "clinic", "pharmacy", "practo"], "Health", ["Health"]),
    (["uber", "ola", "rapido", "irctc", "indigo", "vistara", "air india", "makemytrip", "metro"], "Travel", ["Travel"]),
    (["salary", "payroll", "neft cr"], "Salary", ["Salary"]),
    (["cashback", "refund", "reversal"], "Refund/Cashback", ["Refund/Cashback"]),
]


def _extract_amount(text: str) -> Optional[float]:
    # Strip "Avl Bal / Available limit" tail first so we pick transaction amount, not balance
    primary = re.split(
        r"\b(?:avl\.?\s*bal|avbl\.?\s*bal|available\s+bal|avail\.?\s*lmt|available\s+limit|bal\s*:|limit\s*:)",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    for target in (primary, text):
        for pat in AMOUNT_PATTERNS:
            m = pat.search(target)
            if m:
                raw = m.group(1).replace(",", "")
                try:
                    val = float(raw)
                    if val > 0:
                        return round(val, 2)
                except ValueError:
                    continue
    return None


def _extract_date(text: str, fallback_date: Optional[str] = None) -> str:
    for pat, fmt in DATE_PATTERNS:
        m = pat.search(text)
        if m:
            matched_str = m.group(0)
            try:
                parsed = datetime.strptime(matched_str, fmt).date()
                return parsed.isoformat()
            except ValueError:
                continue
    if fallback_date and re.match(r"^\d{4}-\d{2}-\d{2}", fallback_date):
        return fallback_date[:10]
    return date.today().isoformat()


def _extract_last4(text: str) -> str:
    for pat in LAST4_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group(1)
    return ""


def _detect_tx_type_and_mode(text: str) -> tuple[str, str, bool]:
    low = text.lower()
    is_atm = any(k in low for k in ("atm", "cash withdrawn", "withdrawn from"))

    # Payment mode detection
    if is_atm:
        mode = "ATM"
    elif "upi" in low or "vpa" in low or "@" in low:
        mode = "UPI"
    elif "credit card" in low or "cc " in low or "card ending" in low or "card xx" in low:
        mode = "Card"
    elif "neft" in low:
        mode = "NEFT"
    elif "imps" in low:
        mode = "IMPS"
    elif "rtgs" in low:
        mode = "RTGS"
    elif any(w in low for w in ("amazon pay", "flipkart", "paytm", "phonepe", "wallet", "fastag")):
        mode = "Wallet"
    else:
        mode = "Bank"

    # Debit vs Credit detection
    # Be careful: "ICICI Bank Acct XX1234 debited ...; SWIGGY credited" is a DEBIT for the user!
    debit_pos = -1
    credit_pos = -1
    for kw in ("debited", "spent", "paid", "withdrawn", "sent", "purchase", "charged", "deducted", "txn of", "transaction of"):
        idx = low.find(kw)
        if idx != -1 and (debit_pos == -1 or idx < debit_pos):
            debit_pos = idx
    for kw in ("credited", "received", "deposited", "cashback", "refunded", "refund of", "salary"):
        idx = low.find(kw)
        if idx != -1 and (credit_pos == -1 or idx < credit_pos):
            credit_pos = idx

    if is_atm:
        return "transfer", mode, True

    if debit_pos != -1 and (credit_pos == -1 or debit_pos <= credit_pos):
        return "expense", mode, False
    if credit_pos != -1:
        return "income", mode, False
    return "expense", mode, False


def _extract_merchant(text: str, tx_type: str, is_atm: bool) -> str:
    if is_atm:
        return "ATM Cash Withdrawal"
    for pat in MERCHANT_PATTERNS:
        m = pat.search(text)
        if m:
            cand = re.sub(r"\s+", " ", m.group(1)).strip(" -:,.;/")
            # Avoid matching account numbers or dates as merchant
            if len(cand) >= 2 and not re.match(r"^(?:rs|inr|a/c|acct|xx|\d{2}[-/]\d{2})", cand, re.I):
                return cand[:80]
    # Fallback by known brand mentions
    low = text.lower()
    for keys, cat, _ in CATEGORY_RULES:
        for k in keys:
            if k in low:
                return k.title()
    return "SMS Credit" if tx_type == "income" else "SMS Expense"


def _suggest_category_and_tags(text: str, merchant: str, is_atm: bool) -> tuple[str, list[str]]:
    if is_atm:
        return "ATM Withdrawal", ["ATM Withdrawal"]
    combined = f"{text} {merchant}".lower()
    for keywords, cat, tags in CATEGORY_RULES:
        if any(k in combined for k in keywords):
            return cat, list(tags)
    return "Other", []


def _match_account(
    text: str,
    sender: str,
    last4: str,
    accounts: list[dict[str, Any]],
    is_atm: bool,
) -> tuple[Optional[int], Optional[int], str, str]:
    """Return (matched_account_id, matched_to_account_id, confidence, reason)."""
    combined = f"{sender} {text}".lower()
    is_card_hint = any(k in combined for k in ("credit card", "card ending", "card xx", "card no", "cc "))
    is_wallet_hint = any(k in combined for k in ("amazon pay", "flipkart", "paytm", "phonepe", "wallet", "fastag"))

    matched_to_id: Optional[int] = None
    if is_atm:
        cash_acc = next((a for a in accounts if a["account_type"] == "cash"), None)
        if cash_acc:
            matched_to_id = cash_acc["id"]

    # 1. Exact last4 match (strongest signal!)
    if last4:
        l4_matches = [a for a in accounts if (a.get("last4") or "").strip() == last4]
        if len(l4_matches) == 1:
            acc = l4_matches[0]
            return acc["id"], matched_to_id, "high", f"Matched by last 4 digits ({last4}) -> {acc['name']}"
        if len(l4_matches) > 1:
            # Disambiguate by account_type or institution name
            for acc in l4_matches:
                if is_card_hint and acc["account_type"] == "credit_card":
                    return acc["id"], matched_to_id, "high", f"Matched card ending {last4} -> {acc['name']}"
                inst = (acc.get("institution") or "").lower()
                if inst and inst.split()[0] in combined:
                    return acc["id"], matched_to_id, "high", f"Matched {acc['institution']} ({last4})"
            return l4_matches[0]["id"], matched_to_id, "medium", f"Matched last 4 digits ({last4})"

    # 2. Wallet match by name/institution
    if is_wallet_hint:
        for acc in accounts:
            if acc["account_type"] == "wallet":
                tokens = [t for t in re.split(r"\s+", f"{acc['name']} {acc['institution']}".lower()) if len(t) > 2]
                if any(tok in combined for tok in tokens):
                    return acc["id"], matched_to_id, "high", f"Matched wallet -> {acc['name']}"

    # 3. Institution / Bank / Card keyword match
    detected_brands = [
        brand for brand, kws in BANK_KEYWORDS.items() if any(kw in combined for kw in kws)
    ]
    if detected_brands:
        candidates = []
        for acc in accounts:
            hay = f"{acc['name']} {acc.get('institution', '')}".lower()
            if any(b in hay for b in detected_brands):
                candidates.append(acc)
        if candidates:
            if is_card_hint:
                cc = [a for a in candidates if a["account_type"] == "credit_card"]
                if cc:
                    return cc[0]["id"], matched_to_id, "medium", f"Matched credit card issuer -> {cc[0]['name']}"
            else:
                banks = [a for a in candidates if a["account_type"] == "bank"]
                if banks:
                    return banks[0]["id"], matched_to_id, "medium", f"Matched bank issuer -> {banks[0]['name']}"
            return candidates[0]["id"], matched_to_id, "medium", f"Matched institution -> {candidates[0]['name']}"

    # 4. Fallback: first matching type if unambiguous
    if is_card_hint:
        ccs = [a for a in accounts if a["account_type"] == "credit_card"]
        if len(ccs) == 1:
            return ccs[0]["id"], matched_to_id, "low", f"Only credit card configured ({ccs[0]['name']})"
    elif accounts:
        banks = [a for a in accounts if a["account_type"] == "bank"]
        if len(banks) == 1:
            return banks[0]["id"], matched_to_id, "low", f"Only bank account configured ({banks[0]['name']})"

    return None, matched_to_id, "none", "No matching account found — please select account manually"


def parse_single_sms(
    sms_text: str,
    accounts: list[dict[str, Any]],
    sender: str = "",
    received_at: Optional[str] = None,
) -> dict[str, Any]:
    cleaned = re.sub(r"\s+", " ", sms_text).strip()
    amount = _extract_amount(cleaned)
    tx_date = _extract_date(cleaned, fallback_date=received_at)
    last4 = _extract_last4(cleaned)
    tx_type, payment_mode, is_atm = _detect_tx_type_and_mode(cleaned)
    merchant = _extract_merchant(cleaned, tx_type, is_atm)
    category, tags = _suggest_category_and_tags(cleaned, merchant, is_atm)

    ref_m = REF_PATTERN.search(cleaned)
    ref_id = ref_m.group(1) if ref_m else f"SMS-{hashlib.sha1(cleaned.encode('utf-8')).hexdigest()[:10]}"

    account_id, to_account_id, confidence, match_reason = _match_account(
        cleaned, sender, last4, accounts, is_atm
    )

    # If ATM withdrawal detected but no cash account exists, fall back to expense
    if tx_type == "transfer" and not to_account_id:
        tx_type = "expense"

    return {
        "parsed": amount is not None,
        "amount": amount,
        "tx_date": tx_date,
        "tx_type": tx_type,
        "merchant": merchant,
        "category": category,
        "tags": tags,
        "payment_mode": payment_mode,
        "last4": last4,
        "reference_id": ref_id,
        "account_id": account_id,
        "to_account_id": to_account_id,
        "confidence": confidence,
        "match_reason": match_reason,
        "raw_sms": cleaned,
    }


def split_sms_messages(blob: str) -> list[str]:
    """Allow pasting either 1 SMS or multiple SMS alerts separated by blank lines or '---'."""
    normalized = blob.replace("\r\n", "\n").strip()
    if not normalized:
        return []
    blocks = re.split(r"\n\s*(?:---+|\n)\s*", normalized)
    result: list[str] = []
    for b in blocks:
        b = b.strip()
        if not b:
            continue
        # If user pasted 1 SMS per line with multiple currency lines, split line-by-line
        lines = [ln.strip() for ln in b.split("\n") if ln.strip()]
        if len(lines) > 1 and all(
            any(p.search(ln) for p in AMOUNT_PATTERNS) for ln in lines
        ):
            result.extend(lines)
        else:
            result.append(" ".join(lines))
    return result


def parse_sms_batch(
    text: str,
    accounts: list[dict[str, Any]],
    sender: str = "",
    received_at: Optional[str] = None,
) -> list[dict[str, Any]]:
    messages = split_sms_messages(text)
    return [parse_single_sms(m, accounts, sender=sender, received_at=received_at) for m in messages]
