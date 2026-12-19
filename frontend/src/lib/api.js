const TOKEN_HEADER = "X-GitWatch-Token";

export function getToken() {
  return window.__GITWATCH_TOKEN__ || "";
}

export async function apiRequest(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    [TOKEN_HEADER]: getToken(),
    ...(options.headers || {}),
  };

  const response = await fetch(path, {
    ...options,
    headers,
  });

  let data = null;
  const text = await response.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }

  if (!response.ok) {
    const errMsg = data?.detail || data?.message || `Erro HTTP ${response.status}`;
    throw new Error(errMsg);
  }
  return data;
}

export function getDesktopBridge() {
  return window.pywebview?.api || null;
}

export function formatRelativeTime(isoDate) {
  if (!isoDate) return "";
  const then = new Date(isoDate).getTime();
  if (Number.isNaN(then)) return "";
  const diffSec = Math.max(0, Math.floor((Date.now() - then) / 1000));
  if (diffSec < 45) return "agora";
  const min = Math.floor(diffSec / 60);
  if (min < 60) return `${min}m`;
  const hrs = Math.floor(min / 60);
  if (hrs < 24) return `${hrs}h`;
  const days = Math.floor(hrs / 24);
  if (days < 30) return `${days}d`;
  const months = Math.floor(days / 30);
  return `${months}me`;
}

export function buildWsUrl() {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const token = encodeURIComponent(getToken());
  return `${proto}//${window.location.host}/ws?token=${token}`;
}
