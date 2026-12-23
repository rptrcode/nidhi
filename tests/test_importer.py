"""Unit tests for CSV, Excel (.xlsx), HTML-disguised .xls import & CSV/XLSX export."""

from __future__ import annotations

import io
from pathlib import Path

import openpyxl

from backend.importer import (
    export_transactions_csv,
    export_transactions_xlsx,
    parse_statement_file,
)


def test_hdfc_csv_with_banner_rows():
    sample_csv = Path(__file__).resolve().parent.parent / "sample_data" / "sample_hdfc_statement.csv"
    res = parse_statement_file("sample_hdfc_statement.csv", sample_csv.read_bytes())
    assert len(res["rows"]) == 6
    assert res["rows"][0]["tx_type"] == "income"
    assert res["rows"][0]["amount"] == 125000.0
    assert res["rows"][1]["category"] == "Electricity"
    assert res["rows"][2]["category"] == "Fuel"
    assert res["rows"][3]["category"] == "Books"
    assert res["rows"][4]["category"] == "Entertainment"
    assert res["rows"][5]["category"] == "Gas"


def test_xlsx_import_and_export_roundtrip():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["SBI Statement"])
    ws.append(["Txn Date", "Description", "Debit", "Credit", "Ref No"])
    ws.append(["10-12-2026", "UPI-BESCOM POWER", 2150.50, "", "UTR1001"])
    ws.append(["11-12-2026", "NEFT SALARY CREDIT", "", 95000.00, "UTR1002"])
    buf = io.BytesIO()
    wb.save(buf)

    parsed = parse_statement_file("sbi.xlsx", buf.getvalue())
    assert len(parsed["rows"]) == 2
    assert parsed["rows"][0]["tx_date"] == "2026-12-10"
    assert parsed["rows"][0]["amount"] == 2150.5
    assert parsed["rows"][0]["tx_type"] == "expense"
    assert parsed["rows"][1]["tx_type"] == "income"
    assert parsed["rows"][1]["amount"] == 95000.0

    # Export to XLSX & CSV
    txs = [
        {
            "tx_date": "2026-12-10",
            "tx_type": "expense",
            "amount": 2150.5,
            "account_name": "SBI",
            "account_type": "bank",
            "to_account_name": None,
            "merchant": "BESCOM",
            "category": "Electricity",
            "tags": ["Electricity", "Utility"],
            "vehicle_name": None,
            "payment_mode": "UPI",
            "source": "excel",
            "reference_id": "UTR1001",
            "notes": "",
        }
    ]
    xlsx_bytes = export_transactions_xlsx(
        txs,
        [{"name": "SBI", "account_type": "bank", "institution": "SBI", "last4": "8810", "balance": 50000, "credit_limit": 0, "due_day": None}],
    )
    wb2 = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    assert "Transactions" in wb2.sheetnames
    assert "Accounts" in wb2.sheetnames
    assert wb2["Transactions"]["G2"].value == "BESCOM"

    csv_bytes = export_transactions_csv(txs)
    assert b"BESCOM" in csv_bytes
    assert b"2150.50" in csv_bytes


def test_html_disguised_xls_import():
    html_xls = b"""
    <html><body><table>
      <tr><th>Date</th><th>Particulars</th><th>Withdrawal</th><th>Deposit</th></tr>
      <tr><td>12/12/2026</td><td>INDIAN OIL FUEL</td><td>1800.00</td><td></td></tr>
      <tr><td>13/12/2026</td><td>AMAZON PAY CASHBACK</td><td></td><td>150.00</td></tr>
    </table></body></html>
    """
    parsed = parse_statement_file("hdfc_export.xls", html_xls)
    assert len(parsed["rows"]) == 2
    assert parsed["rows"][0]["amount"] == 1800.0
    assert parsed["rows"][0]["category"] == "Fuel"
    assert parsed["rows"][1]["tx_type"] == "income"
    assert parsed["rows"][1]["amount"] == 150.0
