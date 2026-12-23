"""FastAPI application for NidhiWealth — single-user Indian personal finance server."""

from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend import analytics, db, importer, sms_parser
from backend.models import (
    AccountCreate,
    AccountUpdate,
    BillCreate,
    BillPayRequest,
    BillUpdate,
    CardPayRequest,
    ImportCommitRequest,
    PeriodType,
    QuotasUpdate,
    ReminderCreate,
    ReminderUpdate,
    RestoreBackupRequest,
    SettingsUpdate,
    SMSCommitRequest,
    SMSParseRequest,
    TagCreate,
    TransactionCreate,
    TransactionUpdate,
    VehicleCreate,
    VehicleUpdate,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="ನಿಧಿ (Nidhi) API",
    version="1.0.0",
    description="Single-user Indian personal finance manager (FastAPI + SQLite).",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Health & Dashboard Analytics
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": "ನಿಧಿ (Nidhi)"}


@app.get("/api/dashboard")
def get_dashboard(period: PeriodType = Query(default="month")) -> dict[str, Any]:
    return analytics.get_wealth_summary(period=period)


# ---------------------------------------------------------------------------
# Settings & Monthly Quotas
# ---------------------------------------------------------------------------
@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return db.get_settings()


@app.put("/api/settings")
def put_settings(payload: SettingsUpdate) -> dict[str, Any]:
    return db.update_settings(payload.model_dump(exclude_none=True))


@app.get("/api/quotas")
def get_quotas(month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$")) -> dict[str, Any]:
    return analytics.get_monthly_quotas(ref_month=month)


@app.put("/api/quotas")
def put_quotas(payload: QuotasUpdate) -> dict[str, Any]:
    mapping = {
        "quota_credit_card": payload.credit_card,
        "quota_bank": payload.bank,
        "quota_cash": payload.cash,
        "quota_wallet": payload.wallet,
    }
    db.update_settings({k: v for k, v in mapping.items() if v is not None})
    return analytics.get_monthly_quotas()


# ---------------------------------------------------------------------------
# Accounts (Banks, Credit Cards, Cash, Wallets)
# ---------------------------------------------------------------------------
@app.get("/api/accounts")
def list_accounts(account_type: Optional[str] = None) -> list[dict[str, Any]]:
    return db.list_accounts(account_type=account_type)


@app.post("/api/accounts", status_code=201)
def create_account(payload: AccountCreate) -> dict[str, Any]:
    return db.create_account(payload.model_dump())


@app.put("/api/accounts/{account_id}")
def update_account(account_id: int, payload: AccountUpdate) -> dict[str, Any]:
    updated = db.update_account(account_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Account not found")
    return updated


@app.delete("/api/accounts/{account_id}")
def delete_account(account_id: int) -> dict[str, bool]:
    ok = db.delete_account(account_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"deleted": True}


@app.post("/api/cards/{card_id}/pay")
def pay_credit_card(card_id: int, payload: CardPayRequest) -> dict[str, Any]:
    card = db.get_account(card_id)
    if not card or card["account_type"] != "credit_card":
        raise HTTPException(status_code=404, detail="Credit card not found")
    src = db.get_account(payload.from_account_id)
    if not src:
        raise HTTPException(status_code=404, detail="Source bank/account not found")
    tx = db.create_transaction(
        {
            "tx_date": payload.paid_date or date.today().isoformat(),
            "tx_type": "transfer",
            "amount": payload.amount,
            "account_id": payload.from_account_id,
            "to_account_id": card_id,
            "merchant": f"{card['name']} Bill Payment",
            "category": "Credit Card Bill",
            "tags": ["Credit Card Bill"],
            "payment_mode": "NEFT",
            "source": "bill_pay",
            "notes": payload.notes or "Credit card bill payment",
        }
    )
    return {"card": db.get_account(card_id), "transaction": tx}


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------
@app.get("/api/transactions")
def list_transactions(
    account_id: Optional[int] = None,
    account_type: Optional[str] = None,
    tx_type: Optional[str] = None,
    category: Optional[str] = None,
    tag: Optional[str] = None,
    vehicle_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=5000),
) -> list[dict[str, Any]]:
    return db.list_transactions(
        account_id=account_id,
        account_type=account_type,
        tx_type=tx_type,
        category=category,
        tag=tag,
        vehicle_id=vehicle_id,
        start_date=start_date,
        end_date=end_date,
        search=search,
        limit=limit,
    )


@app.post("/api/transactions", status_code=201)
def create_transaction(payload: TransactionCreate) -> dict[str, Any]:
    try:
        return db.create_transaction(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/transactions/{tx_id}")
def update_transaction(tx_id: int, payload: TransactionUpdate) -> dict[str, Any]:
    try:
        updated = db.update_transaction(tx_id, payload.model_dump(exclude_unset=True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return updated


@app.delete("/api/transactions/{tx_id}")
def delete_transaction(tx_id: int) -> dict[str, bool]:
    if not db.delete_transaction(tx_id):
        raise HTTPException(status_code=404, detail="Transaction not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Bills (Electricity, Gas, Utilities)
# ---------------------------------------------------------------------------
@app.get("/api/bills")
def list_bills() -> list[dict[str, Any]]:
    return db.list_bills()


@app.post("/api/bills", status_code=201)
def create_bill(payload: BillCreate) -> dict[str, Any]:
    return db.create_bill(payload.model_dump())


@app.put("/api/bills/{bill_id}")
def update_bill(bill_id: int, payload: BillUpdate) -> dict[str, Any]:
    updated = db.update_bill(bill_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Bill not found")
    return updated


@app.delete("/api/bills/{bill_id}")
def delete_bill(bill_id: int) -> dict[str, bool]:
    if not db.delete_bill(bill_id):
        raise HTTPException(status_code=404, detail="Bill not found")
    return {"deleted": True}


@app.post("/api/bills/{bill_id}/pay")
def pay_bill(bill_id: int, payload: BillPayRequest) -> dict[str, Any]:
    try:
        return db.pay_bill(
            bill_id=bill_id,
            account_id=payload.account_id,
            amount=payload.amount,
            paid_date=payload.paid_date,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Vehicles (Car / Bike Management)
# ---------------------------------------------------------------------------
@app.get("/api/vehicles")
def list_vehicles() -> list[dict[str, Any]]:
    return db.list_vehicles()


@app.post("/api/vehicles", status_code=201)
def create_vehicle(payload: VehicleCreate) -> dict[str, Any]:
    return db.create_vehicle(payload.model_dump())


@app.put("/api/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: int, payload: VehicleUpdate) -> dict[str, Any]:
    updated = db.update_vehicle(vehicle_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return updated


@app.delete("/api/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: int) -> dict[str, bool]:
    if not db.delete_vehicle(vehicle_id):
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Reminders & Tags
# ---------------------------------------------------------------------------
@app.get("/api/reminders")
def list_reminders() -> dict[str, Any]:
    return {
        "unified": analytics.get_unified_reminders(),
        "custom": db.list_custom_reminders(),
    }


@app.post("/api/reminders", status_code=201)
def create_reminder(payload: ReminderCreate) -> dict[str, Any]:
    return db.create_reminder(payload.model_dump())


@app.put("/api/reminders/{reminder_id}")
def update_reminder(reminder_id: int, payload: ReminderUpdate) -> dict[str, Any]:
    updated = db.update_reminder(reminder_id, payload.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return updated


@app.delete("/api/reminders/{reminder_id}")
def delete_reminder(reminder_id: int) -> dict[str, bool]:
    if not db.delete_reminder(reminder_id):
        raise HTTPException(status_code=404, detail="Reminder not found")
    return {"deleted": True}


@app.get("/api/tags")
def list_tags() -> list[dict[str, Any]]:
    return db.list_tags()


@app.post("/api/tags", status_code=201)
def create_tag(payload: TagCreate) -> dict[str, Any]:
    return db.create_tag(payload.name, payload.color, payload.icon)


@app.delete("/api/tags/{tag_id}")
def delete_tag(tag_id: int) -> dict[str, bool]:
    if not db.delete_tag(tag_id):
        raise HTTPException(status_code=404, detail="Tag not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# SMS Copy-Paste Parser (Android-Ready Contract)
# ---------------------------------------------------------------------------
@app.post("/api/sms/parse")
def parse_sms(payload: SMSParseRequest) -> dict[str, Any]:
    accounts = db.list_accounts()
    results = sms_parser.parse_sms_batch(
        payload.text,
        accounts=accounts,
        sender=payload.sender,
        received_at=payload.received_at,
    )
    for item in results:
        if item.get("account_id") and item.get("amount"):
            item["is_duplicate"] = db.transaction_exists(
                account_id=item["account_id"],
                tx_date=item["tx_date"],
                amount=item["amount"],
                merchant=item["merchant"],
                reference_id=item.get("reference_id", ""),
            )
        else:
            item["is_duplicate"] = False
    return {"items": results, "count": len(results)}


@app.post("/api/sms/commit")
def commit_sms(payload: SMSCommitRequest) -> dict[str, Any]:
    created = []
    for item in payload.items:
        tx_data = item.model_dump()
        tx_data["source"] = "sms"
        created.append(db.create_transaction(tx_data))
    return {"created_count": len(created), "transactions": created}


# ---------------------------------------------------------------------------
# CSV / Excel (.xlsx / .xls) Statement Import & Export
# ---------------------------------------------------------------------------
@app.post("/api/import/preview")
async def preview_statement(
    file: UploadFile = File(...),
    account_id: Optional[int] = Query(default=None),
) -> dict[str, Any]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    parsed = importer.parse_statement_file(file.filename or "upload.csv", content)
    if account_id is not None:
        for row in parsed["rows"]:
            row["is_duplicate"] = db.transaction_exists(
                account_id=account_id,
                tx_date=row["tx_date"],
                amount=row["amount"],
                merchant=row["merchant"],
                reference_id=row.get("reference_id", ""),
            )
    else:
        for row in parsed["rows"]:
            row["is_duplicate"] = False
    return parsed


@app.post("/api/import/commit")
def commit_statement(payload: ImportCommitRequest) -> dict[str, Any]:
    acc = db.get_account(payload.account_id)
    if not acc:
        raise HTTPException(status_code=404, detail="Target account not found")
    imported = 0
    skipped_dups = 0
    for item in payload.items:
        if payload.skip_duplicates and db.transaction_exists(
            account_id=payload.account_id,
            tx_date=item.tx_date,
            amount=item.amount,
            merchant=item.merchant,
            reference_id=item.reference_id,
        ):
            skipped_dups += 1
            continue
        db.create_transaction(
            {
                "tx_date": item.tx_date,
                "tx_type": item.tx_type,
                "amount": item.amount,
                "account_id": payload.account_id,
                "merchant": item.merchant,
                "category": item.category,
                "tags": item.tags,
                "payment_mode": item.payment_mode,
                "source": payload.source,
                "reference_id": item.reference_id,
                "notes": item.notes,
            }
        )
        imported += 1
    return {"imported": imported, "skipped_duplicates": skipped_dups}


@app.get("/api/export/csv")
def export_csv(
    account_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Response:
    txs = db.list_transactions(
        account_id=account_id, start_date=start_date, end_date=end_date, limit=10000
    )
    data = importer.export_transactions_csv(txs)
    fname = f"nidhi_wealth_transactions_{date.today().isoformat()}.csv"
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/api/export/xlsx")
def export_xlsx(
    account_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Response:
    txs = db.list_transactions(
        account_id=account_id, start_date=start_date, end_date=end_date, limit=10000
    )
    accounts = db.list_accounts()
    data = importer.export_transactions_xlsx(txs, accounts)
    fname = f"nidhi_wealth_export_{date.today().isoformat()}.xlsx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/api/export/json")
def export_json_backup() -> Response:
    payload = db.export_backup_json()
    fname = f"nidhi_wealth_backup_{date.today().isoformat()}.json"
    return Response(
        content=json.dumps(payload, indent=2).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.post("/api/backup/restore")
def restore_backup(payload: RestoreBackupRequest) -> dict[str, Any]:
    counts = db.restore_backup_json(payload.data, replace=payload.replace)
    return {"restored": True, "counts": counts}


@app.post("/api/backup/restore-file")
async def restore_backup_file(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    try:
        data = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON backup file") from exc
    counts = db.restore_backup_json(data, replace=True)
    return {"restored": True, "counts": counts}


@app.post("/api/admin/reset")
def admin_reset() -> dict[str, bool]:
    db.reset_database()
    return {"reset": True}


@app.post("/api/admin/load-demo")
def admin_load_demo() -> dict[str, Any]:
    counts = db.load_demo_data()
    return {"loaded": True, "counts": counts}


# ---------------------------------------------------------------------------
# Static Frontend SPA Mount
# ---------------------------------------------------------------------------
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        return JSONResponse({"detail": "Frontend not found"}, status_code=404)  # type: ignore[return-value]
    return FileResponse(str(index_path))


@app.get("/manifest.json", include_in_schema=False)
def serve_manifest() -> FileResponse:
    return FileResponse(str(FRONTEND_DIR / "manifest.json"), media_type="application/manifest+json")
