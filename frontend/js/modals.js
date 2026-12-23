/**
 * Interactive modals for NidhiWealth:
 * Manual Transaction, Account/Card/Wallet/Cash, Bill & Bill Pay, Card Pay, Vehicle, Reminder.
 */

import { api, esc, formatINR, showToast, todayISO } from "./api.js";

const overlay = () => document.getElementById("modalOverlay");
const box = () => document.getElementById("modalBox");
const titleEl = () => document.getElementById("modalTitle");
const bodyEl = () => document.getElementById("modalBody");

export function closeModal() {
  overlay()?.classList.add("hidden");
  box()?.classList.remove("wide");
}

export function openModal(title, html, { wide = false, onMount } = {}) {
  titleEl().textContent = title;
  bodyEl().innerHTML = html;
  box().classList.toggle("wide", Boolean(wide));
  overlay().classList.remove("hidden");
  if (typeof onMount === "function") {
    onMount(bodyEl());
  }
}

export function initModalShell() {
  document.getElementById("modalCloseBtn")?.addEventListener("click", closeModal);
  overlay()?.addEventListener("click", (e) => {
    if (e.target === overlay()) closeModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !overlay()?.classList.contains("hidden")) {
      closeModal();
    }
  });
}

// ---------------------------------------------------------------------------
// 1. Manual Transaction Modal (supports Bank / Credit Card / Cash / Wallet)
// ---------------------------------------------------------------------------
export function openTransactionModal(state, onSaved, existing = null, preset = {}) {
  const accounts = state.accounts || [];
  if (!accounts.length) {
    openModal(
      "Create an Account First",
      `
      <div class="empty-state">
        <div class="empty-state-icon">🏛</div>
        <h3>No accounts added yet</h3>
        <p>Add a Bank account, Credit Card, Cash wallet, or Digital Wallet (Amazon Pay / Flipkart) to start recording transactions.</p>
        <div class="empty-actions">
          <button class="btn btn-primary" id="goCreateBank">+ Add Bank</button>
          <button class="btn btn-soft" id="goCreateCard">+ Add Credit Card</button>
          <button class="btn btn-outline" id="goCreateCash">+ Add Cash</button>
          <button class="btn btn-outline" id="goCreateWallet">+ Add Wallet</button>
        </div>
      </div>
      `,
      {
        onMount: (root) => {
          root.querySelector("#goCreateBank").onclick = () => openAccountModal("bank", onSaved);
          root.querySelector("#goCreateCard").onclick = () => openAccountModal("credit_card", onSaved);
          root.querySelector("#goCreateCash").onclick = () => openAccountModal("cash", onSaved);
          root.querySelector("#goCreateWallet").onclick = () => openAccountModal("wallet", onSaved);
        },
      }
    );
    return;
  }

  const txType = existing?.tx_type || preset.tx_type || "expense";
  const selectedAccId = existing?.account_id || preset.account_id || accounts[0].id;
  const selectedAcc = accounts.find((a) => a.id === selectedAccId) || accounts[0];
  let filterType = selectedAcc.account_type;
  const selectedTags = new Set(existing?.tags || (preset.category ? [preset.category] : []));
  const allTags = state.tags || [];
  const vehicles = state.vehicles || [];

  const renderAccountOptions = (atype, currentId) => {
    const filtered = atype === "all" ? accounts : accounts.filter((a) => a.account_type === atype);
    const list = filtered.length ? filtered : accounts;
    return list
      .map(
        (a) =>
          `<option value="${a.id}" ${Number(currentId) === a.id ? "selected" : ""}>${esc(a.name)} (${a.account_type.replace("_", " ")})${a.last4 ? ` ••${esc(a.last4)}` : ""}</option>`
      )
      .join("");
  };

  const allAccOpts = accounts
    .map(
      (a) =>
        `<option value="${a.id}" ${Number(existing?.to_account_id || preset.to_account_id) === a.id ? "selected" : ""}>${esc(a.name)} (${a.account_type.replace("_", " ")})</option>`
    )
    .join("");

  const html = `
    <form id="txForm">
      <div class="form-grid">
        <div class="form-group full">
          <label>Transaction Type</label>
          <div class="period-pills" id="txTypePills">
            <button type="button" class="pill-btn ${txType === "expense" ? "active" : ""}" data-type="expense">Expense</button>
            <button type="button" class="pill-btn ${txType === "income" ? "active" : ""}" data-type="income">Income / Credit</button>
            <button type="button" class="pill-btn ${txType === "transfer" ? "active" : ""}" data-type="transfer">Transfer / ATM / Card Pay</button>
          </div>
          <input type="hidden" name="tx_type" value="${txType}" />
        </div>

        <div class="form-group full">
          <label>Account Type Filter</label>
          <div class="period-pills" id="accTypeFilter">
            <button type="button" class="pill-btn ${filterType === "bank" ? "active" : ""}" data-atype="bank">Bank</button>
            <button type="button" class="pill-btn ${filterType === "credit_card" ? "active" : ""}" data-atype="credit_card">Credit Card</button>
            <button type="button" class="pill-btn ${filterType === "cash" ? "active" : ""}" data-atype="cash">Cash</button>
            <button type="button" class="pill-btn ${filterType === "wallet" ? "active" : ""}" data-atype="wallet">Wallet</button>
            <button type="button" class="pill-btn" data-atype="all">All</button>
          </div>
        </div>

        <div class="form-group">
          <label id="srcAccLabel">${txType === "transfer" ? "From Account" : "Account"}</label>
          <select class="form-control" name="account_id" id="txAccountSelect" required>
            ${renderAccountOptions(filterType, selectedAccId)}
          </select>
        </div>

        <div class="form-group ${txType === "transfer" ? "" : "hidden"}" id="toAccWrap">
          <label>To Account (Card / Cash / Wallet / Bank)</label>
          <select class="form-control" name="to_account_id" id="txToAccountSelect">
            <option value="">-- Select destination --</option>
            ${allAccOpts}
          </select>
        </div>

        <div class="form-group">
          <label>Amount (₹ INR)</label>
          <input class="form-control" name="amount" type="number" step="0.01" min="0.01" required placeholder="e.g. 1250" value="${existing?.amount ?? ""}" />
        </div>

        <div class="form-group">
          <label>Date</label>
          <input class="form-control" name="tx_date" type="date" required value="${existing?.tx_date || todayISO()}" />
        </div>

        <div class="form-group full">
          <label>Merchant / Description</label>
          <input class="form-control" name="merchant" type="text" required placeholder="e.g. IndianOil Petrol, BESCOM Bill, Crossword Books, Cash Vegetables" value="${esc(existing?.merchant || "")}" />
        </div>

        <div class="form-group">
          <label>Primary Category</label>
          <select class="form-control" name="category">
            ${allTags
              .map(
                (t) =>
                  `<option value="${esc(t.name)}" ${(existing?.category || preset.category || "Other") === t.name ? "selected" : ""}>${esc(t.name)}</option>`
              )
              .join("")}
          </select>
        </div>

        <div class="form-group">
          <label>Payment Mode</label>
          <select class="form-control" name="payment_mode">
            ${["UPI", "Card", "Cash", "Wallet", "NEFT", "IMPS", "NetBanking", "ATM", "AutoDebit", "Other"]
              .map(
                (m) =>
                  `<option value="${m}" ${(existing?.payment_mode || (filterType === "cash" ? "Cash" : filterType === "credit_card" ? "Card" : filterType === "wallet" ? "Wallet" : "UPI")) === m ? "selected" : ""}>${m}</option>`
              )
              .join("")}
          </select>
        </div>

        <div class="form-group full">
          <label>Tags (click to toggle — Entertainment, Education, Books, Utility, etc.)</label>
          <div class="tag-picker" id="txTagPicker">
            ${allTags
              .slice(0, 18)
              .map(
                (t) =>
                  `<button type="button" class="tag-chip ${selectedTags.has(t.name) ? "selected" : ""}" data-tag="${esc(t.name)}">${esc(t.name)}</button>`
              )
              .join("")}
          </div>
        </div>

        <div class="form-group">
          <label>Link to Car / Bike (Optional)</label>
          <select class="form-control" name="vehicle_id">
            <option value="">None</option>
            ${vehicles
              .map(
                (v) =>
                  `<option value="${v.id}" ${Number(existing?.vehicle_id || preset.vehicle_id) === v.id ? "selected" : ""}>${esc(v.name)} (${esc(v.reg_number || v.vehicle_type)})</option>`
              )
              .join("")}
          </select>
        </div>

        <div class="form-group">
          <label>Notes</label>
          <input class="form-control" name="notes" type="text" placeholder="Optional memo..." value="${esc(existing?.notes || "")}" />
        </div>
      </div>

      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelTxBtn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Changes" : "Save Entry"}</button>
      </div>
    </form>
  `;

  openModal(existing ? "Edit Transaction" : "Add Manual Transaction", html, {
    onMount: (root) => {
      const form = root.querySelector("#txForm");
      const accSelect = root.querySelector("#txAccountSelect");
      const toWrap = root.querySelector("#toAccWrap");
      const srcLabel = root.querySelector("#srcAccLabel");

      root.querySelectorAll("#txTypePills .pill-btn").forEach((btn) => {
        btn.onclick = () => {
          root.querySelectorAll("#txTypePills .pill-btn").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          const t = btn.dataset.type;
          form.tx_type.value = t;
          toWrap.classList.toggle("hidden", t !== "transfer");
          srcLabel.textContent = t === "transfer" ? "From Account" : "Account";
        };
      });

      root.querySelectorAll("#accTypeFilter .pill-btn").forEach((btn) => {
        btn.onclick = () => {
          root.querySelectorAll("#accTypeFilter .pill-btn").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          const atype = btn.dataset.atype;
          accSelect.innerHTML = renderAccountOptions(atype, accSelect.value);
          if (atype === "cash") form.payment_mode.value = "Cash";
          else if (atype === "credit_card") form.payment_mode.value = "Card";
          else if (atype === "wallet") form.payment_mode.value = "Wallet";
        };
      });

      root.querySelectorAll("#txTagPicker .tag-chip").forEach((chip) => {
        chip.onclick = () => {
          const tg = chip.dataset.tag;
          if (selectedTags.has(tg)) {
            selectedTags.delete(tg);
            chip.classList.remove("selected");
          } else {
            selectedTags.add(tg);
            chip.classList.add("selected");
          }
        };
      });

      root.querySelector("#cancelTxBtn").onclick = closeModal;

      form.onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(form);
        const category = fd.get("category") || "Other";
        const tagsArr = Array.from(new Set([...selectedTags, category]));
        const payload = {
          tx_date: fd.get("tx_date"),
          tx_type: fd.get("tx_type"),
          amount: Number(fd.get("amount")),
          account_id: Number(fd.get("account_id")),
          to_account_id: fd.get("tx_type") === "transfer" && fd.get("to_account_id") ? Number(fd.get("to_account_id")) : null,
          merchant: String(fd.get("merchant") || "").trim(),
          category,
          tags: tagsArr,
          vehicle_id: fd.get("vehicle_id") ? Number(fd.get("vehicle_id")) : null,
          payment_mode: fd.get("payment_mode"),
          notes: String(fd.get("notes") || "").trim(),
        };
        if (payload.tx_type === "transfer" && (!payload.to_account_id || payload.to_account_id === payload.account_id)) {
          showToast("Please choose a different destination account for transfer.", true);
          return;
        }
        try {
          if (existing) {
            await api(`/api/transactions/${existing.id}`, { method: "PUT", body: payload });
            showToast("Transaction updated");
          } else {
            await api("/api/transactions", { method: "POST", body: payload });
            showToast("Transaction added");
          }
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}

// ---------------------------------------------------------------------------
// 2. Account Modal (Bank, Credit Card, Cash, Digital Wallet)
// ---------------------------------------------------------------------------
export function openAccountModal(accountType, onSaved, existing = null) {
  const type = existing?.account_type || accountType || "bank";
  const titles = {
    bank: existing ? "Edit Bank Account" : "Add Bank Account",
    credit_card: existing ? "Edit Credit Card" : "Add Credit Card",
    cash: existing ? "Edit Cash Account" : "Add Cash Wallet",
    wallet: existing ? "Edit Digital Wallet" : "Add Digital Wallet (Amazon / Flipkart / Paytm)",
  };
  const placeholders = {
    bank: { name: "e.g. HDFC Savings", inst: "HDFC Bank / SBI / ICICI / Axis" },
    credit_card: { name: "e.g. HDFC Millennia Card", inst: "HDFC Bank / ICICI / SBI Card" },
    cash: { name: "e.g. Cash in Hand", inst: "Cash" },
    wallet: { name: "e.g. Amazon Pay / Flipkart", inst: "Amazon / Flipkart / Paytm / PhonePe" },
  };
  const ph = placeholders[type] || placeholders.bank;

  const html = `
    <form id="accForm">
      <div class="form-grid">
        <div class="form-group">
          <label>Account Name</label>
          <input class="form-control" name="name" required placeholder="${ph.name}" value="${esc(existing?.name || (type === "cash" ? "Cash in Hand" : ""))}" />
        </div>
        <div class="form-group">
          <label>${type === "wallet" ? "Wallet Provider" : "Bank / Institution"}</label>
          <input class="form-control" name="institution" placeholder="${ph.inst}" value="${esc(existing?.institution || (type === "cash" ? "Cash" : ""))}" />
        </div>

        ${
          type === "bank" || type === "credit_card"
            ? `
            <div class="form-group">
              <label>Last 4 Digits (used for SMS auto-matching!)</label>
              <input class="form-control" name="last4" maxlength="4" pattern="\\d{0,4}" placeholder="e.g. 4521" value="${esc(existing?.last4 || "")}" />
            </div>`
            : ""
        }

        <div class="form-group">
          <label>${type === "credit_card" ? "Current Outstanding / Usage (₹)" : "Opening / Current Balance (₹)"}</label>
          <input class="form-control" name="balance" type="number" step="0.01" value="${existing?.balance ?? 0}" required />
        </div>

        ${
          type === "credit_card"
            ? `
            <div class="form-group">
              <label>Credit Limit / Max Usage (₹)</label>
              <input class="form-control" name="credit_limit" type="number" step="0.01" min="0" required placeholder="e.g. 200000" value="${existing?.credit_limit ?? ""}" />
            </div>
            <div class="form-group">
              <label>Statement / Billing Day (1–31)</label>
              <input class="form-control" name="billing_day" type="number" min="1" max="31" placeholder="e.g. 12" value="${existing?.billing_day ?? ""}" />
            </div>
            <div class="form-group">
              <label>Bill Payment Due Day (1–31)</label>
              <input class="form-control" name="due_day" type="number" min="1" max="31" placeholder="e.g. 2" value="${existing?.due_day ?? ""}" />
            </div>`
            : ""
        }

        <div class="form-group">
          <label>Optional Account Monthly Quota (₹)</label>
          <input class="form-control" name="monthly_quota" type="number" step="100" min="0" value="${existing?.monthly_quota ?? 0}" />
        </div>

        <div class="form-group">
          <label>Accent Color</label>
          <input class="form-control" name="color" type="color" value="${existing?.color || (type === "credit_card" ? "#7C69EF" : type === "cash" ? "#10B981" : type === "wallet" ? "#F59E0B" : "#4F6BED")}" />
        </div>

        <div class="form-group full">
          <label>Notes</label>
          <input class="form-control" name="notes" placeholder="Optional details (IFSC, rewards, wallet mobile...)" value="${esc(existing?.notes || "")}" />
        </div>
      </div>

      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelAccBtn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Account" : "Create Account"}</button>
      </div>
    </form>
  `;

  openModal(titles[type] || "Account", html, {
    onMount: (root) => {
      root.querySelector("#cancelAccBtn").onclick = closeModal;
      root.querySelector("#accForm").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        const payload = {
          name: String(fd.get("name")).trim(),
          account_type: type,
          institution: String(fd.get("institution") || "").trim(),
          last4: String(fd.get("last4") || "").trim(),
          balance: Number(fd.get("balance") || 0),
          credit_limit: Number(fd.get("credit_limit") || 0),
          billing_day: fd.get("billing_day") ? Number(fd.get("billing_day")) : null,
          due_day: fd.get("due_day") ? Number(fd.get("due_day")) : null,
          monthly_quota: Number(fd.get("monthly_quota") || 0),
          color: String(fd.get("color") || "#7C69EF"),
          notes: String(fd.get("notes") || "").trim(),
        };
        try {
          if (existing) {
            await api(`/api/accounts/${existing.id}`, { method: "PUT", body: payload });
            showToast("Account updated");
          } else {
            await api("/api/accounts", { method: "POST", body: payload });
            showToast("Account added");
          }
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}

// ---------------------------------------------------------------------------
// 3. Pay Credit Card Bill Modal
// ---------------------------------------------------------------------------
export function openPayCardModal(card, accounts, onSaved) {
  const paySources = accounts.filter((a) => a.account_type !== "credit_card");
  if (!paySources.length) {
    showToast("Add a Bank or Wallet account first to pay this credit card bill.", true);
    return;
  }
  const html = `
    <form id="payCardForm">
      <p style="font-size:0.86rem;color:var(--text-secondary);margin-bottom:14px;">
        Pay <strong>${esc(card.name)}</strong> (current usage: <strong>${formatINR(card.balance)}</strong>).
        This records a transfer from your bank to the card without double-counting expenses.
      </p>
      <div class="form-grid">
        <div class="form-group">
          <label>Pay From Account</label>
          <select class="form-control" name="from_account_id" required>
            ${paySources.map((a) => `<option value="${a.id}">${esc(a.name)} (${formatINR(a.balance)})</option>`).join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Payment Amount (₹)</label>
          <input class="form-control" name="amount" type="number" step="0.01" min="0.01" required value="${card.balance > 0 ? card.balance : ""}" />
        </div>
        <div class="form-group">
          <label>Payment Date</label>
          <input class="form-control" name="paid_date" type="date" required value="${todayISO()}" />
        </div>
        <div class="form-group">
          <label>Notes</label>
          <input class="form-control" name="notes" placeholder="e.g. Full statement due" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelPayCard">Cancel</button>
        <button type="submit" class="btn btn-primary">Record Card Payment</button>
      </div>
    </form>
  `;
  openModal(`Pay ${card.name}`, html, {
    onMount: (root) => {
      root.querySelector("#cancelPayCard").onclick = closeModal;
      root.querySelector("#payCardForm").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
          await api(`/api/cards/${card.id}/pay`, {
            method: "POST",
            body: {
              from_account_id: Number(fd.get("from_account_id")),
              amount: Number(fd.get("amount")),
              paid_date: fd.get("paid_date"),
              notes: String(fd.get("notes") || "").trim(),
            },
          });
          showToast("Credit card payment recorded");
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}

// ---------------------------------------------------------------------------
// 4. Bills (Electricity, Gas, Utilities) & Pay Bill Modal
// ---------------------------------------------------------------------------
export function openBillModal(accounts, onSaved, existing = null) {
  const html = `
    <form id="billForm">
      <div class="form-grid">
        <div class="form-group">
          <label>Bill Name</label>
          <input class="form-control" name="name" required placeholder="e.g. Home Electricity / Piped Gas" value="${esc(existing?.name || "")}" />
        </div>
        <div class="form-group">
          <label>Bill Type</label>
          <select class="form-control" name="bill_type">
            ${[
              ["electricity", "Electricity"],
              ["gas", "Gas (PNG / LPG)"],
              ["water", "Water"],
              ["broadband", "Broadband / Wi-Fi"],
              ["mobile", "Mobile Postpaid"],
              ["dth", "DTH / Cable"],
              ["insurance", "Insurance"],
              ["rent", "Rent"],
              ["other", "Other Utility"],
            ]
              .map(([v, l]) => `<option value="${v}" ${(existing?.bill_type || "electricity") === v ? "selected" : ""}>${l}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Provider (BESCOM / Tata Power / MGL / IGL / Indane)</label>
          <input class="form-control" name="provider" placeholder="e.g. BESCOM / Mahanagar Gas" value="${esc(existing?.provider || "")}" />
        </div>
        <div class="form-group">
          <label>Consumer / CA / BP Number</label>
          <input class="form-control" name="consumer_number" placeholder="Optional consumer ID" value="${esc(existing?.consumer_number || "")}" />
        </div>
        <div class="form-group">
          <label>Expected / Bill Amount (₹)</label>
          <input class="form-control" name="amount" type="number" step="0.01" min="0" required value="${existing?.amount ?? ""}" />
        </div>
        <div class="form-group">
          <label>Next Due Date</label>
          <input class="form-control" name="due_date" type="date" required value="${existing?.due_date || todayISO()}" />
        </div>
        <div class="form-group">
          <label>Billing Cycle</label>
          <select class="form-control" name="recurrence">
            ${["monthly", "bimonthly", "quarterly", "yearly", "once"]
              .map((r) => `<option value="${r}" ${(existing?.recurrence || "monthly") === r ? "selected" : ""}>${r}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Default Payment Account</label>
          <select class="form-control" name="default_account_id">
            <option value="">Choose when paying</option>
            ${accounts
              .map((a) => `<option value="${a.id}" ${Number(existing?.default_account_id) === a.id ? "selected" : ""}>${esc(a.name)}</option>`)
              .join("")}
          </select>
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelBillBtn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Bill" : "Add Bill"}</button>
      </div>
    </form>
  `;
  openModal(existing ? "Edit Utility Bill" : "Add Electricity / Gas / Utility Bill", html, {
    onMount: (root) => {
      root.querySelector("#cancelBillBtn").onclick = closeModal;
      root.querySelector("#billForm").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        const payload = {
          name: String(fd.get("name")).trim(),
          bill_type: fd.get("bill_type"),
          provider: String(fd.get("provider") || "").trim(),
          consumer_number: String(fd.get("consumer_number") || "").trim(),
          amount: Number(fd.get("amount") || 0),
          due_date: fd.get("due_date"),
          recurrence: fd.get("recurrence"),
          default_account_id: fd.get("default_account_id") ? Number(fd.get("default_account_id")) : null,
        };
        try {
          if (existing) {
            await api(`/api/bills/${existing.id}`, { method: "PUT", body: payload });
            showToast("Bill updated");
          } else {
            await api("/api/bills", { method: "POST", body: payload });
            showToast("Bill added");
          }
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}

export function openPayBillModal(bill, accounts, onSaved) {
  if (!accounts.length) {
    showToast("Add a Bank, Credit Card, Cash, or Wallet account first to pay bills.", true);
    return;
  }
  const html = `
    <form id="payBillForm">
      <p style="font-size:0.86rem;color:var(--text-secondary);margin-bottom:14px;">
        Marking <strong>${esc(bill.name)}</strong> as paid creates an expense transaction and automatically schedules the next due date.
      </p>
      <div class="form-grid">
        <div class="form-group">
          <label>Pay Using Account</label>
          <select class="form-control" name="account_id" required>
            ${accounts
              .map(
                (a) =>
                  `<option value="${a.id}" ${Number(bill.default_account_id) === a.id ? "selected" : ""}>${esc(a.name)} (${a.account_type.replace("_", " ")})</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Amount Paid (₹)</label>
          <input class="form-control" name="amount" type="number" step="0.01" min="0.01" required value="${bill.amount || ""}" />
        </div>
        <div class="form-group">
          <label>Paid Date</label>
          <input class="form-control" name="paid_date" type="date" required value="${todayISO()}" />
        </div>
        <div class="form-group">
          <label>Notes</label>
          <input class="form-control" name="notes" placeholder="Receipt / ref number" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelPayBill">Cancel</button>
        <button type="submit" class="btn btn-primary">Confirm Payment</button>
      </div>
    </form>
  `;
  openModal(`Pay ${bill.name}`, html, {
    onMount: (root) => {
      root.querySelector("#cancelPayBill").onclick = closeModal;
      root.querySelector("#payBillForm").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
          await api(`/api/bills/${bill.id}/pay`, {
            method: "POST",
            body: {
              account_id: Number(fd.get("account_id")),
              amount: Number(fd.get("amount")),
              paid_date: fd.get("paid_date"),
              notes: String(fd.get("notes") || "").trim(),
            },
          });
          showToast("Bill paid and next cycle scheduled");
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}

// ---------------------------------------------------------------------------
// 5. Vehicle Modal (Car / Bike) & Custom Reminder Modal
// ---------------------------------------------------------------------------
export function openVehicleModal(onSaved, existing = null) {
  const html = `
    <form id="vehForm">
      <div class="form-grid">
        <div class="form-group">
          <label>Vehicle Name</label>
          <input class="form-control" name="name" required placeholder="e.g. Honda City / Royal Enfield Hunter" value="${esc(existing?.name || "")}" />
        </div>
        <div class="form-group">
          <label>Type</label>
          <select class="form-control" name="vehicle_type">
            ${["car", "bike", "scooter", "other"]
              .map((v) => `<option value="${v}" ${(existing?.vehicle_type || "car") === v ? "selected" : ""}>${v.toUpperCase()}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Registration Number</label>
          <input class="form-control" name="reg_number" placeholder="e.g. MH-12-AB-1234" value="${esc(existing?.reg_number || "")}" />
        </div>
        <div class="form-group">
          <label>Fuel Type</label>
          <select class="form-control" name="fuel_type">
            ${["petrol", "diesel", "ev", "cng", "hybrid"]
              .map((f) => `<option value="${f}" ${(existing?.fuel_type || "petrol") === f ? "selected" : ""}>${f.toUpperCase()}</option>`)
              .join("")}
          </select>
        </div>
        <div class="form-group">
          <label>Current Odometer (km)</label>
          <input class="form-control" name="odometer_km" type="number" min="0" value="${existing?.odometer_km ?? 0}" />
        </div>
        <div class="form-group">
          <label>Insurance Renewal Due</label>
          <input class="form-control" name="insurance_due" type="date" value="${existing?.insurance_due || ""}" />
        </div>
        <div class="form-group">
          <label>PUC Renewal Due</label>
          <input class="form-control" name="puc_due" type="date" value="${existing?.puc_due || ""}" />
        </div>
        <div class="form-group">
          <label>Next Service Due</label>
          <input class="form-control" name="service_due" type="date" value="${existing?.service_due || ""}" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelVehBtn">Cancel</button>
        <button type="submit" class="btn btn-primary">${existing ? "Save Vehicle" : "Add Vehicle"}</button>
      </div>
    </form>
  `;
  openModal(existing ? "Edit Vehicle" : "Add Car / Bike", html, {
    onMount: (root) => {
      root.querySelector("#cancelVehBtn").onclick = closeModal;
      root.querySelector("#vehForm").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        const payload = {
          name: String(fd.get("name")).trim(),
          vehicle_type: fd.get("vehicle_type"),
          reg_number: String(fd.get("reg_number") || "").trim(),
          fuel_type: fd.get("fuel_type"),
          odometer_km: Number(fd.get("odometer_km") || 0),
          insurance_due: fd.get("insurance_due") || null,
          puc_due: fd.get("puc_due") || null,
          service_due: fd.get("service_due") || null,
        };
        try {
          if (existing) {
            await api(`/api/vehicles/${existing.id}`, { method: "PUT", body: payload });
            showToast("Vehicle updated");
          } else {
            await api("/api/vehicles", { method: "POST", body: payload });
            showToast("Vehicle added");
          }
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}

export function openReminderModal(onSaved) {
  const html = `
    <form id="remForm">
      <div class="form-grid">
        <div class="form-group full">
          <label>Reminder Title</label>
          <input class="form-control" name="title" required placeholder="e.g. Pay HDFC Credit Card / Car Insurance Renewal" />
        </div>
        <div class="form-group">
          <label>Category</label>
          <select class="form-control" name="reminder_type">
            <option value="bill">Bill Payment</option>
            <option value="credit_card">Credit Card</option>
            <option value="vehicle">Vehicle</option>
            <option value="custom" selected>Custom</option>
          </select>
        </div>
        <div class="form-group">
          <label>Due Date</label>
          <input class="form-control" name="due_date" type="date" required value="${todayISO()}" />
        </div>
        <div class="form-group">
          <label>Amount (₹, optional)</label>
          <input class="form-control" name="amount" type="number" step="0.01" min="0" value="0" />
        </div>
        <div class="form-group">
          <label>Notes</label>
          <input class="form-control" name="notes" placeholder="Optional note" />
        </div>
      </div>
      <div class="modal-footer">
        <button type="button" class="btn btn-outline" id="cancelRemBtn">Cancel</button>
        <button type="submit" class="btn btn-primary">Add Reminder</button>
      </div>
    </form>
  `;
  openModal("Add Payment Reminder", html, {
    onMount: (root) => {
      root.querySelector("#cancelRemBtn").onclick = closeModal;
      root.querySelector("#remForm").onsubmit = async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
          await api("/api/reminders", {
            method: "POST",
            body: {
              title: String(fd.get("title")).trim(),
              reminder_type: fd.get("reminder_type"),
              due_date: fd.get("due_date"),
              amount: Number(fd.get("amount") || 0),
              notes: String(fd.get("notes") || "").trim(),
            },
          });
          showToast("Reminder added");
          closeModal();
          await onSaved();
        } catch (err) {
          showToast(err.message, true);
        }
      };
    },
  });
}
