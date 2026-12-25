/**
 * Central HTTP client for Nidhi Wealth Desktop Web.
 * Routes all fetch() calls through one boundary with Bearer auth and error parsing.
 */

const TOKEN_STORAGE_KEY = "nidhi_owner_token";
const DEFAULT_TIMEOUT_MS = 12_000;

export class ApiError extends Error {
  constructor(message, { status = 0, detail = null, isNetworkError = false } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.isNetworkError = isNetworkError;
  }
}

function formatErrorDetail(payload, status) {
  if (!payload || typeof payload !== "object") {
    return status ? `Request failed (HTTP ${status})` : "Unable to reach the Nidhi Wealth server.";
  }
  const { detail } = payload;
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => {
        const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : "";
        return field ? `${field}: ${item.msg}` : item.msg;
      })
      .join(" · ");
  }
  return `Request failed (HTTP ${status})`;
}

export function createApiClient({ baseUrl = "" } = {}) {
  let unauthorizedHandler = null;

  function getToken() {
    try {
      return window.sessionStorage.getItem(TOKEN_STORAGE_KEY) || "";
    } catch {
      return "";
    }
  }

  function setToken(token) {
    try {
      if (token) {
        window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
      } else {
        window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch {
      // Ignore storage quota errors in restricted browser contexts.
    }
  }

  function clearToken() {
    setToken("");
  }

  function onUnauthorized(handler) {
    unauthorizedHandler = handler;
  }

  async function request(path, { method = "GET", body = undefined, auth = true, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), timeoutMs);
    const headers = { Accept: "application/json" };

    if (auth) {
      const token = getToken();
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
    }
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
    }

    let response;
    try {
      response = await window.fetch(`${baseUrl}${path}`, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      });
    } catch (err) {
      window.clearTimeout(timer);
      const message = err?.name === "AbortError"
        ? "Server request timed out. Check your connection and retry."
        : "Cannot connect to the Nidhi Wealth server.";
      throw new ApiError(message, { status: 0, isNetworkError: true });
    }
    window.clearTimeout(timer);

    if (response.status === 204) {
      return null;
    }

    let payload = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      try {
        payload = await response.json();
      } catch {
        payload = null;
      }
    }

    if (!response.ok) {
      const message = formatErrorDetail(payload, response.status);
      if (response.status === 401 && auth) {
        clearToken();
        if (typeof unauthorizedHandler === "function") {
          unauthorizedHandler(message);
        }
      }
      throw new ApiError(message, { status: response.status, detail: payload?.detail ?? null });
    }

    return payload;
  }

  return {
    getToken,
    setToken,
    clearToken,
    onUnauthorized,
    request,
    get: (path, opts) => request(path, { ...opts, method: "GET" }),
    post: (path, body, opts) => request(path, { ...opts, method: "POST", body }),
    put: (path, body, opts) => request(path, { ...opts, method: "PUT", body }),
    del: (path, opts) => request(path, { ...opts, method: "DELETE" }),
  };
}
