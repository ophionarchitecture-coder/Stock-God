// Same-origin by default: in dev the Vite proxy forwards /api to the FastAPI
// server, so the app also works from a phone on the LAN. Set VITE_API_URL for
// deployments that serve the API from a different origin.
const API = (import.meta.env.VITE_API_URL as string | undefined) ?? "";

export type Market = "US" | "NGX";
export type Bar = { Date: string; Open: number; High: number; Low: number; Close: number; Volume: number };
export type Quote = {
  Ticker: string; Price: number; "Change %": number | null; Volume: number | null;
  "Day High": number | null; "Day Low": number | null; "52W High": number | null;
  "52W Low": number | null; "Market Cap": number | null; Currency: string;
};
export type Factor = { Factor: string; Reading: string; Score: number; Weight: number; Contribution: number };
export type Score = {
  score: number; label: string; conviction: number; agreement: number;
  explanation: string; factors: Factor[];
  proof?: { Horizon: string; Signal: string; Samples: number; "Win Rate": number; "Avg Return": number }[];
};
export type Alert = { market: Market; ticker: string; condition: string; threshold: number; note?: string };
export type EvaluatedAlert = Alert & { current: number | null; hit: boolean };
export type Clock = {
  status: string; exchange: string; time_local: string; date_et: string; color: string;
};
export type UserInfo = { user: string };

let token: string | null = localStorage.getItem("sg_token");

export function setToken(value: string | null) {
  token = value;
  if (value) localStorage.setItem("sg_token", value);
  else localStorage.removeItem("sg_token");
}

export function hasToken() {
  return Boolean(token);
}

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (res.status === 401) {
    setToken(null);
    window.dispatchEvent(new Event("sg-unauthorized"));
    throw new Error("Session expired");
  }
  if (!res.ok) throw new Error((await res.text()) || `HTTP ${res.status}`);
  return res.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    req<{ token: string; user: string }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  me: () => req<UserInfo>("/api/auth/me"),
  changePassword: (oldPassword: string, newPassword: string) =>
    req<{ message: string }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old: oldPassword, new: newPassword }),
    }),
  clock: (market: Market) => req<Clock>(`/api/market/clock?market=${market}`),
  quotes: (symbols: string[], market: Market) =>
    req<Quote[]>(`/api/quotes?symbols=${encodeURIComponent(symbols.join(","))}&market=${market}`),
  history: (symbol: string, market: Market, period = "1y", interval = "1d") =>
    req<Bar[]>(`/api/history/${encodeURIComponent(symbol)}?market=${market}&period=${period}&interval=${interval}`),
  score: (symbol: string, market: Market) =>
    req<Score>(`/api/score/${encodeURIComponent(symbol)}?market=${market}`),
  search: (q: string, market: Market) =>
    req<{ symbol: string; name: string }[]>(`/api/search?q=${encodeURIComponent(q)}&market=${market}`),
  universe: () => req<{ Symbol: string; Name: string; MarketCap: number | null; Price: number | null }[]>("/api/ngx/universe"),
  fx: () => req<{ usd_ngn: number | null; rates: Record<string, number> }>("/api/fx"),
  inflation: (country = "NG") =>
    req<{ country: string; series: { year: number; inflation: number }[] }>(`/api/inflation?country=${country}`),
  alerts: () => req<Alert[]>("/api/alerts"),
  addAlert: (alert: Alert) => req<Alert[]>("/api/alerts", { method: "POST", body: JSON.stringify(alert) }),
  deleteAlert: (index: number) => req<Alert[]>(`/api/alerts/${index}`, { method: "DELETE" }),
  evaluateAlerts: () => req<EvaluatedAlert[]>("/api/alerts/evaluate"),
  portfolio: () => req<Record<string, unknown>[]>("/api/portfolio"),
  addPosition: (p: { market: string; ticker: string; shares: number; avg_cost: number; date?: string }) =>
    req<Record<string, unknown>[]>("/api/portfolio", { method: "POST", body: JSON.stringify(p) }),
  deletePosition: (index: number) =>
    req<Record<string, unknown>[]>(`/api/portfolio/${index}`, { method: "DELETE" }),
  compare: (a: string, b: string, ma: Market, mb: Market, period = "2y") =>
    req<{ a: CompareSide; b: CompareSide; series: { date: string; a: number; b: number }[] }>(
      `/api/compare?a=${a}&b=${b}&ma=${ma}&mb=${mb}&period=${period}`),
  ngxDividends: (symbol: string) =>
    req<{ annual: number | null; yield_pct: number | null; frequency: string | null;
      history: { "Ex-Date": string; Amount: number }[] }>(`/api/ngx/dividends/${symbol}`),
  ngxNews: (symbol: string) =>
    req<{ title: string; publisher: string; link: string; when: string }[]>(`/api/ngx/news/${symbol}`),
  fundamentals: (symbol: string, market: Market) =>
    req<{
      name: string; sector: string; industry: string; description: string;
      market_cap: number | null; pe_ratio: string | number | null;
      annual_dividend: number | null; dividend_yield_pct: number | null;
      frequency: string | null; last_ex: string | null; last_pay: string | null;
      payout_pct: number | null; dividend_history: { "Ex-Date": string; Amount: number }[];
    }>(`/api/fundamentals/${symbol}?market=${market}`),
  advisor: (symbol: string, market: Market, persona = "Balanced") =>
    req<{ symbol: string; score: number; label: string; provider: string; answer: string;
      context: { price: number; holdings: Record<string, unknown>[] };
      factors: Factor[] }>("/api/advisor", {
      method: "POST", body: JSON.stringify({ symbol, market, persona }),
    }),
};

export type CompareSide = {
  symbol: string; market: Market; last: number; total_return_pct: number;
  cagr_pct: number; vol_pct: number; max_dd_pct: number; sessions: number;
};
