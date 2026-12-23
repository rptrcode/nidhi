"""Exercise the Phase 0 account and expense flow on one authorized USB phone."""

import argparse
import json
import logging
import re
import subprocess
import time
from urllib.request import urlopen
from xml.etree import ElementTree

PACKAGE = "com.nidhiwealth"
BANK = "Demo Bank"
EXPENSE = "Groceries"
ACCOUNTS = "/api/accounts"
LEDGER = "/api/transactions/expenses"
logger = logging.getLogger(__name__)


class Phone:
    """Drive the installed app using ADB and app-owned accessibility nodes."""

    def __init__(self, adb: str) -> None:
        self.adb = adb

    def shell(self, *args: str) -> str:
        return subprocess.check_output(
            [self.adb, "-d", "shell", *args], text=True, timeout=20
        )

    def launch(self) -> None:
        """Open a fresh app process on the phone."""
        self.shell("am", "force-stop", PACKAGE)
        self.shell("am", "start", "-W", "-n", f"{PACKAGE}/.MainActivity")

    def find(self, label: str) -> ElementTree.Element:
        """Wait for one visible app-owned control or value."""
        labels = []
        for _ in range(5):
            raw = self.shell("uiautomator", "dump", "/dev/tty")
            start, end = raw.find("<?xml"), raw.rfind("</hierarchy>")
            if start >= 0 and end >= 0:
                root = ElementTree.fromstring(raw[start : end + len("</hierarchy>")])
                nodes = [node for node in root.iter("node") if node.get("package") == PACKAGE]
                for node in nodes:
                    if label in (node.get("text"), node.get("content-desc")):
                        return node
                labels = [node.get("text") for node in nodes if node.get("text")]
            time.sleep(0.4)
        raise AssertionError(f"Missing {label!r} in Nidhi Wealth. Visible labels: {labels}")

    def tap(self, label: str) -> None:
        """Tap the center of a visible app-owned control."""
        bounds = self.find(label).get("bounds", "")
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", bounds))
        self.shell("input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))

    def enter(self, label: str, value: str) -> None:
        """Fill a form field and dismiss the software keyboard."""
        self.tap(label)
        self.shell("input", "text", value.replace(" ", "%s"))
        self.shell("input", "keyevent", "KEYCODE_BACK")


def read_api(path: str) -> list[dict]:
    """Read the running disposable FastAPI instance."""
    with urlopen(f"http://127.0.0.1:9169{path}", timeout=3) as response:
        return json.load(response)


def record(phone: Phone) -> None:
    """Create a bank account and expense on a fresh development instance."""
    assert read_api(ACCOUNTS) == [] and read_api(LEDGER) == [], "Use a fresh disposable database"
    phone.launch()
    phone.find("No bank accounts yet.")
    phone.enter("Account name", BANK)
    phone.enter("Opening balance (₹, optional)", "1000")
    phone.tap("Save bank account")
    phone.find("Bank account saved.")
    phone.find("₹1,000.00")
    phone.tap("Expenses")
    phone.tap("Save expense")
    phone.find("Enter a description of 1–120 characters.")
    phone.enter("Expense description", EXPENSE)
    phone.tap("Save expense")
    phone.find("Enter an amount greater than zero, with up to two decimal places.")
    assert read_api(LEDGER) == []
    assert read_api(ACCOUNTS)[0]["balance_paise"] == 100_000
    phone.enter("Expense amount (₹)", "125")
    phone.tap("Save expense")
    phone.find("Expense saved.")
    verify(phone)


def verify(phone: Phone) -> None:
    """Verify exact recorded state after relaunch, including after a server restart."""
    account, = read_api(ACCOUNTS)
    expense, = read_api(LEDGER)
    assert (account["name"], account["balance_paise"]) == (BANK, 87_500), account
    assert (expense["description"], expense["amount_paise"], expense["account_id"]) == (
        EXPENSE, 12_500, account["id"],
    ), expense
    phone.launch()
    phone.find("₹875.00")
    phone.tap("Expenses")
    phone.find("Demo Bank · ₹875.00")
    phone.find(EXPENSE)
    phone.find("₹125.00")
    logger.info("Phone and API agree on the ₹125 expense and ₹875 balance after relaunch.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=("record", "verify"))
    parser.add_argument("--adb", default="adb")
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    phone = Phone(arguments.adb)
    if arguments.step == "record":
        record(phone)
    else:
        verify(phone)
