# NidhiWealth Troubleshooting Guide

This guide tracks resolved non-trivial issues, root causes, and fixes for NidhiWealth.

---

## Android Phone UI Dump Returns a Null Root Node

- **Symptoms:** `uiautomator dump` returns `null root node` even with Nidhi Wealth visible on an unlocked phone.
- **Fallback:** Run the same smoke steps with the visible app controls and verify the screenshots and FastAPI responses. Use USB forwarding to port 9169 and a disposable SQLite database. Keep USB stay-awake enabled on the test phone. If the phone is locked, ask the owner to unlock it.

## USB Debug Build Stops Reaching FastAPI After Reconnect

- **Symptoms:** The Galaxy appears in ADB after reconnecting, but owner sign-in reports a connection error.
- **Fix:** Check `adb reverse --list`, then re-create the forwarding rule for the intended disposable FastAPI instance and confirm health through USB before retrying sign-in.

## Scan Inbox Crashes While Requesting SMS Permission

- **Symptoms:** Tapping **Scan inbox** crashes the Android app with `IllegalArgumentException: Can only use lower 16 bits for requestCode`.
- **Root cause:** `MainActivity` uses `FragmentActivity` for AndroidX biometric prompts. Biometric 1.1.0 pulled Fragment 1.2.5, which conflicts with the Activity Result permission launcher from Activity 1.10.1.
- **Fix:** Pin `androidx.fragment:fragment-ktx` to 1.9.2 in `android/app/build.gradle.kts`. The resolved remote runtime selects Fragment 1.9.2 for both the direct dependency and Biometric's older transitive requirement. Clear transaction-review feedback when a history scan starts so a previous account-save error is not shown as a scan result.
- **Verification:** The HTTPS remote build and `testRemoteUnitTest` pass. The resolved runtime dependency report selects Fragment 1.9.2. The final APK is installed. A live **Scan inbox** attempt should still be checked after relaunch to confirm the SMS permission request and selected date range complete without a crash.

## Android CLI Gradle Build Reports Empty Java Trust Anchors

- **Symptoms:** The Gradle wrapper starts, then HTTPS requests fail with `the trustAnchors parameter must be non-empty`.
- **Root cause:** An extracted Ubuntu JDK can contain a `cacerts` symlink to a system trust store that was never created because the package was extracted without installation.
- **Fix:** Set `JAVA_HOME` to a complete JDK with a working trust store. For the staged Phase 0.3 build, pointing `javax.net.ssl.trustStore` at the `cacerts` bundled with Android CLI allowed Gradle to resolve dependencies and build the APK.

## Indian Bank `.xls` Downloads Fail Strict Binary Excel Parsers

- **Symptoms:** Uploading an `.xls` statement downloaded from HDFC, SBI, or ICICI fails with `xlrd.biffh.XLRDError: Unsupported format, or corrupt file`.
- **Root Cause:** Many Indian bank portals save HTML `<table>` markup or tab-separated text with a `.xls` file extension rather than true BIFF8 binary Excel format.
- **Fix ([`backend/importer.py`](backend/importer.py)):** `_read_raw_rows()` tries `xlrd` first for true binary `.xls` files and falls back automatically to `_HTMLTableParser` (for HTML tables) or TSV/CSV decoding.
- **Prevention / Verification:** Covered by `tests/test_importer.py` (`test_html_disguised_xls_import`). Run `.venv/bin/pytest tests/test_importer.py -v`.

## SMS Amount Extraction Picking Available Balance Instead of Transaction Amount

- **Symptoms:** Bank SMS alerts containing both transaction amount and `Avl Bal: Rs.98,110` or `Avl Lmt: Rs.1,80,000` could extract the wrong number if regex order changes.
- **Root Cause:** Multiple `Rs.`/`INR` currency tokens appear in a single Indian bank SMS alert.
- **Fix ([`backend/sms_parser.py`](backend/sms_parser.py)):** `_extract_amount()` strips everything after `Avl Bal` / `Available Limit` / `Bal:` before scanning for the primary transaction amount.
- **Prevention / Verification:** Verified across HDFC, SBI, ICICI, Axis, Amazon Pay, and Flipkart SMS cases in `tests/test_sms_parser.py`.
