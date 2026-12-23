"""CSV, Excel (.xlsx / .xls) statement importer and CSV / XLSX exporter for NidhiWealth."""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from html.parser import HTMLParser
from typing import Any, Optional

import openpyxl
from openpyxl.styles import Font, PatternFill

from backend.sms_parser import _suggest_category_and_tags

DATE_HEADERS = {"date", "txn date", "transaction date", "value dt", "value date", "posting date", "tx_date", "tran date"}
DESC_HEADERS = {"narration", "description", "particulars", "details", "merchant", "remarks", "transaction remarks", "payee"}
DEBIT_HEADERS = {"withdrawal amt.", "withdrawal", "debit", "debit amount", "dr", "withdrawal amt", "debit amt"}
CREDIT_HEADERS = {"deposit amt.", "deposit", "credit", "credit amount", "cr", "deposit amt", "credit amt"}
AMOUNT_HEADERS = {"amount", "txn amount", "transaction amount", "value", "inr"}
TYPE_HEADERS = {"type", "tx_type", "dr/cr", "cr/dr", "transaction type", "drcr"}
REF_HEADERS = {"chq./ref.no.", "ref no", "ref no./cheque no.", "reference", "reference_id", "utr", "ref"}
CAT_HEADERS = {"category", "tag", "tags"}

DATE_FORMATS = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d/%m/%y",
    "%d-%m-%y",
    "%d-%b-%Y",
    "%d-%b-%y",
    "%d %b %Y",
    "%d %b %y",
    "%m/%d/%Y",
    "%Y/%m/%d",
)


class _HTMLTableParser(HTMLParser):
    """Fallback parser for Indian bank .xls exports that are actually HTML tables."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._cur_row: list[str] = []
        self._cur_cell: list[str] = []
        self._in_cell = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        t = tag.lower()
        if t == "tr":
            self._cur_row = []
        elif t in ("td", "th"):
            self._in_cell = True
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._in_cell:
            self._in_cell = False
            self._cur_row.append(" ".join("".join(self._cur_cell).split()))
        elif t == "tr" and self._cur_row:
            self.rows.append(self._cur_row)
            self._cur_row = []

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cur_cell.append(data)


def _clean_number(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return round(float(val), 2)
    s = str(val).strip()
    if not s or s in ("-", "--", "NA", "N/A", "null", "None"):
        return None
    # Strip currency symbols, commas, Dr/Cr suffix
    s = re.sub(r"(?:rs\.?|inr|₹|,|\s)", "", s, flags=re.IGNORECASE)
    s = re.sub(r"(?:dr|cr)$", "", s, flags=re.IGNORECASE)
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def _parse_date_value(val: Any) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    s = str(val).strip()
    if not s:
        return None
    # Strip trailing time if present (e.g. "14/12/2026 10:15:00")
    s_date = s.split(" ")[0] if re.match(r"^\d{2,4}[-/]\d{2}[-/]\d{2,4}\s+\d{2}:", s) else s
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(s_date, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def _read_raw_rows(filename: str, content: bytes) -> list[list[Any]]:
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()

    if ext == "xlsx":
        wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        ws = wb.active
        rows = [[cell for cell in row] for row in ws.iter_rows(values_only=True)]
        wb.close()
        return rows

    if ext == "xls":
        # 1) Try true binary BIFF .xls via xlrd
        try:
            import xlrd

            book = xlrd.open_workbook(file_contents=content)
            sheet = book.sheet_by_index(0)
            out: list[list[Any]] = []
            for r in range(sheet.nrows):
                row_vals: list[Any] = []
                for c in range(sheet.ncols):
                    cell = sheet.cell(r, c)
                    if cell.ctype == xlrd.XL_CELL_DATE:
                        dt = xlrd.xldate_as_datetime(cell.value, book.datemode)
                        row_vals.append(dt.date().isoformat())
                    else:
                        row_vals.append(cell.value)
                out.append(row_vals)
            return out
        except Exception:
            pass

        # 2) Fallback: Indian banks often export HTML table or TSV with .xls extension
        text = content.decode("utf-8-sig", errors="replace")
        if "<table" in text.lower() or "<tr" in text.lower():
            parser = _HTMLTableParser()
            parser.feed(text)
            if parser.rows:
                return parser.rows
        delim = "\t" if "\t" in text else ","
        return list(csv.reader(io.StringIO(text), delimiter=delim))

    # Default: CSV
    text = content.decode("utf-8-sig", errors="replace")
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return list(csv.reader(io.StringIO(text), dialect))
    except csv.Error:
        return list(csv.reader(io.StringIO(text)))


def _detect_header_and_columns(rows: list[list[Any]]) -> tuple[int, dict[str, int]]:
    """Scan top rows to locate the real statement header row (skipping bank banner lines)."""
    best_idx = 0
    best_map: dict[str, int] = {}
    best_score = -1

    for idx, row in enumerate(rows[:35]):
        col_map: dict[str, int] = {}
        for c_idx, cell in enumerate(row):
            h = re.sub(r"\s+", " ", str(cell or "")).strip().lower()
            if not h:
                continue
            if "date" not in col_map and (h in DATE_HEADERS or "date" in h):
                col_map["date"] = c_idx
            elif "desc" not in col_map and (h in DESC_HEADERS or any(k in h for k in ("narrat", "desc", "particul", "merchant", "remark"))):
                col_map["desc"] = c_idx
            elif "debit" not in col_map and (h in DEBIT_HEADERS or "withdraw" in h or "debit" in h):
                col_map["debit"] = c_idx
            elif "credit" not in col_map and (h in CREDIT_HEADERS or "deposit" in h or "credit" in h):
                col_map["credit"] = c_idx
            elif "amount" not in col_map and (h in AMOUNT_HEADERS or "amount" in h):
                col_map["amount"] = c_idx
            elif "type" not in col_map and (h in TYPE_HEADERS):
                col_map["type"] = c_idx
            elif "ref" not in col_map and (h in REF_HEADERS or "ref" in h or "utr" in h):
                col_map["ref"] = c_idx
            elif "category" not in col_map and (h in CAT_HEADERS):
                col_map["category"] = c_idx

        score = len(col_map)
        if "date" in col_map and ("debit" in col_map or "credit" in col_map or "amount" in col_map):
            score += 5
        if score > best_score:
            best_score = score
            best_idx = idx
            best_map = col_map

    return best_idx, best_map


def parse_statement_file(filename: str, content: bytes) -> dict[str, Any]:
    """Parse uploaded CSV / XLSX / XLS file into normalized transaction previews."""
    rows = _read_raw_rows(filename, content)
    if not rows:
        return {"rows": [], "headers": [], "warnings": ["File appears to be empty."], "skipped": 0}

    header_idx, col_map = _detect_header_and_columns(rows)
    headers = [str(c or "").strip() for c in rows[header_idx]]
    warnings: list[str] = []

    if "date" not in col_map:
        warnings.append("Could not automatically find a Date column; please verify file headers.")
    if "debit" not in col_map and "credit" not in col_map and "amount" not in col_map:
        warnings.append("Could not find Debit/Credit/Amount columns.")

    parsed_rows: list[dict[str, Any]] = []
    skipped = 0

    for row in rows[header_idx + 1 :]:
        if not row or all(str(c or "").strip() == "" for c in row):
            continue

        def _cell(key: str) -> Any:
            idx = col_map.get(key)
            return row[idx] if (idx is not None and idx < len(row)) else None

        tx_date = _parse_date_value(_cell("date"))
        if not tx_date:
            skipped += 1
            continue

        raw_desc = str(_cell("desc") or "").strip()
        merchant = re.sub(r"\s+", " ", raw_desc)[:120] or "Imported Transaction"

        debit_val = _clean_number(_cell("debit"))
        credit_val = _clean_number(_cell("credit"))
        single_amt = _clean_number(_cell("amount"))
        raw_type = str(_cell("type") or "").strip().lower()

        tx_type: Optional[str] = None
        amount: Optional[float] = None

        if debit_val and debit_val > 0:
            tx_type = "expense"
            amount = abs(debit_val)
        elif credit_val and credit_val > 0:
            tx_type = "income"
            amount = abs(credit_val)
        elif single_amt is not None and single_amt != 0:
            if raw_type in ("cr", "credit", "income", "deposit"):
                tx_type = "income"
                amount = abs(single_amt)
            elif raw_type in ("dr", "debit", "expense", "withdrawal"):
                tx_type = "expense"
                amount = abs(single_amt)
            elif raw_type == "transfer":
                tx_type = "transfer"
                amount = abs(single_amt)
            else:
                tx_type = "income" if single_amt > 0 and "debit" not in raw_type else "expense"
                if single_amt < 0:
                    tx_type = "expense"
                    amount = abs(single_amt)
                else:
                    # In single-amount Indian CSVs without Dr/Cr, positive is usually expense unless credit keyword
                    is_cr_hint = any(k in merchant.lower() for k in ("salary", "neft cr", "refund", "cashback", "interest", "credited"))
                    tx_type = "income" if is_cr_hint else "expense"
                    amount = abs(single_amt)

        if not amount or amount <= 0 or not tx_type:
            skipped += 1
            continue

        explicit_cat = str(_cell("category") or "").strip()
        if explicit_cat:
            category = explicit_cat
            tags = [explicit_cat]
        else:
            category, tags = _suggest_category_and_tags(merchant, merchant, is_atm=("atm" in merchant.lower()))

        ref_id = str(_cell("ref") or "").strip()[:48]
        mode = (
            "UPI"
            if "upi" in merchant.lower()
            else ("NEFT" if "neft" in merchant.lower() else ("IMPS" if "imps" in merchant.lower() else ("ATM" if "atm" in merchant.lower() else "Bank")))
        )

        parsed_rows.append(
            {
                "tx_date": tx_date,
                "tx_type": tx_type,
                "amount": round(amount, 2),
                "merchant": merchant,
                "category": category,
                "tags": tags,
                "payment_mode": mode,
                "reference_id": ref_id,
                "notes": "",
            }
        )

    return {
        "rows": parsed_rows,
        "headers": headers,
        "detected_columns": col_map,
        "warnings": warnings,
        "skipped": skipped,
    }


def export_transactions_csv(transactions: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Date",
            "Type",
            "Amount (INR)",
            "Account",
            "Account Type",
            "To Account",
            "Merchant / Description",
            "Category",
            "Tags",
            "Vehicle",
            "Payment Mode",
            "Source",
            "Reference",
            "Notes",
        ]
    )
    for t in transactions:
        tags = ", ".join(t.get("tags") or [])
        writer.writerow(
            [
                t["tx_date"],
                t["tx_type"],
                f"{float(t['amount']):.2f}",
                t.get("account_name", ""),
                t.get("account_type", ""),
                t.get("to_account_name") or "",
                t["merchant"],
                t["category"],
                tags,
                t.get("vehicle_name") or "",
                t.get("payment_mode", ""),
                t.get("source", ""),
                t.get("reference_id", ""),
                t.get("notes", ""),
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


def export_transactions_xlsx(
    transactions: list[dict[str, Any]], accounts: list[dict[str, Any]]
) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Transactions"

    header_fill = PatternFill(start_color="EAE8FE", end_color="EAE8FE", fill_type="solid")
    header_font = Font(bold=True, color="3B2E8F")

    headers = [
        "Date",
        "Type",
        "Amount (INR)",
        "Account",
        "Account Type",
        "To Account",
        "Merchant",
        "Category",
        "Tags",
        "Vehicle",
        "Payment Mode",
        "Source",
        "Reference",
        "Notes",
    ]
    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for t in transactions:
        ws.append(
            [
                t["tx_date"],
                t["tx_type"],
                float(t["amount"]),
                t.get("account_name", ""),
                t.get("account_type", ""),
                t.get("to_account_name") or "",
                t["merchant"],
                t["category"],
                ", ".join(t.get("tags") or []),
                t.get("vehicle_name") or "",
                t.get("payment_mode", ""),
                t.get("source", ""),
                t.get("reference_id", ""),
                t.get("notes", ""),
            ]
        )

    ws_acc = wb.create_sheet(title="Accounts")
    acc_headers = ["Name", "Type", "Institution", "Last 4", "Balance / Usage (INR)", "Credit Limit", "Due Day"]
    ws_acc.append(acc_headers)
    for cell in ws_acc[1]:
        cell.fill = header_fill
        cell.font = header_font
    for a in accounts:
        ws_acc.append(
            [
                a["name"],
                a["account_type"],
                a.get("institution", ""),
                a.get("last4", ""),
                float(a["balance"]),
                float(a.get("credit_limit", 0.0)),
                a.get("due_day") or "",
            ]
        )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
