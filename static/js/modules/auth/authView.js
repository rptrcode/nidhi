/**
 * Humble view for the owner sign-in screen.
 */

import { escapeHtml } from "../../core/formatters.js";

export function createAuthView(container) {
  function render({ busy = false, error = "", notice = "" } = {}, handlers = {}) {
    container.innerHTML = `
      <div class="card auth-card">
        <div class="auth-hero">
          <img src="/static/icons/nidhi-icon.svg" alt="" width="48" height="48" class="brand-logo" />
          <div>
            <h1>ನಿಧಿ · Nidhi Wealth</h1>
            <p>Owner sign-in for your INR accounts and ledger</p>
          </div>
        </div>

        <form id="sign-in-form" class="form-stack" novalidate>
          ${notice ? `<div class="field-hint">${escapeHtml(notice)}</div>` : ""}
          ${error ? `<div class="form-error" role="alert">${escapeHtml(error)}</div>` : ""}

          <div class="field">
            <label for="owner-password">Owner password</label>
            <input
              id="owner-password"
              name="password"
              type="password"
              autocomplete="current-password"
              placeholder="Enter owner password"
              ${busy ? "disabled" : ""}
              required
            />
          </div>

          <button type="submit" class="btn btn-primary" ${busy ? "disabled" : ""}>
            ${busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      </div>
    `;

    const form = container.querySelector("#sign-in-form");
    const input = container.querySelector("#owner-password");
    if (form && handlers.onSubmit) {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        handlers.onSubmit(input?.value ?? "");
      });
    }
    if (!busy && input) {
      input.focus();
    }
  }

  return { render };
}
