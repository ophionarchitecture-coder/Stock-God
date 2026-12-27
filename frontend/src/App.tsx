import { useCallback, useEffect, useRef, useState } from "react";
import { ColorType, createChart, type Time, type UTCTimestamp } from "lightweight-charts";
import {
  api, hasToken, setToken,
  type Alert, type Bar, type Clock, type EvaluatedAlert, type Market, type Quote, type Score,
} from "./api/client";
import { BacktesterView, CompareView, NgxPicksView, PortfolioView } from "./views/Batch1";
import { AiAdvisorView, DataExplorerView, DeepDiveView, TravelFundView } from "./views/Batch2";

const ROUTES = [
  "Command Center", "AI Advisor", "Backtester", "Portfolio", "Data Explorer", "Deep Dive",
  "NGX Picks", "Compare", "Alerts", "Travel Fund", "Currency Inflation",
] as const;
type Route = (typeof ROUTES)[number];

const DEFAULT_WATCH: Record<Market, string[]> = {
  US: ["AAPL", "MSFT", "NVDA", "TSLA", "SPY", "QQQ"],
  NGX: ["DANGCEM", "GTCO", "ZENITHBANK", "MTNN", "BUACEMENT", "FIRSTHOLDCO"],
};

const TIMEFRAMES: Record<string, [string, string]> = {
  "1D": ["5d", "15m"], "1W": ["1mo", "1h"], "1M": ["1mo", "1d"],
  "3M": ["3mo", "1d"], "1Y": ["1y", "1d"], "ALL": ["max", "1d"],
};
const NGX_TIMEFRAMES: Record<string, [string, string]> = {
  "1D": ["1mo", "1d"], "1W": ["3mo", "1wk"], "1M": ["1mo", "1d"],
  "3M": ["3mo", "1d"], "1Y": ["1y", "1d"], "ALL": ["max", "1d"],
};

const CURRENCY: Record<Market, string> = { US: "$", NGX: "₦" };

function toTime(date: string): Time {
  const iso = date.replace(" ", "T");
  if (iso.includes("T00:00:00")) return iso.slice(0, 10);
  return Math.floor(new Date(iso).getTime() / 1000) as UTCTimestamp;
}

function fmt(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return value.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function price(value: number | null | undefined, market: Market): string {
  return value === null || value === undefined ? "—" : `${CURRENCY[market]}${fmt(value)}`;
}

function pct(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${value >= 0 ? "+" : ""}${fmt(value)}%`;
}

function deltaColor(value: number | null | undefined): string {
  return (value ?? 0) >= 0 ? "text-up" : "text-down";
}

function Tile({ label, value, onClick, hint }: { label: string; value: string; onClick?: () => void; hint?: string }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!onClick}
      title={hint}
      className={`panel min-h-[44px] px-3 py-2 text-left ${onClick ? "cursor-pointer hover:border-slate" : "cursor-default"}`}
    >
      <div className="text-[10px] uppercase tracking-wider text-slate">{label}</div>
      <div className="num truncate text-sm font-semibold text-[#E6EAF2]">{value}</div>
    </button>
  );
}

function Login({ onDone }: { onDone: () => void }) {
  const [username, setUsername] = useState("ofibia");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api.login(username, password);
      setToken(res.token);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <form onSubmit={submit} className="panel w-full max-w-sm space-y-3 p-6">
        <div className="text-xl font-bold">👑 Stock God</div>
        <div className="text-xs text-slate">Institutional terminal · sign in to continue</div>
        <label className="block text-xs text-slate">
          Username
          <input value={username} onChange={(e) => setUsername(e.target.value)}
            className="mt-1 w-full rounded border border-hairline bg-canvas px-3 py-2 text-sm text-[#E6EAF2] outline-none focus:border-slate" />
        </label>
        <label className="block text-xs text-slate">
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded border border-hairline bg-canvas px-3 py-2 text-sm text-[#E6EAF2] outline-none focus:border-slate" />
        </label>
        {error && <div className="text-xs text-down">{error}</div>}
        <button disabled={busy} type="submit"
          className="w-full rounded border border-hairline bg-surface px-3 py-2 text-sm font-semibold hover:border-slate disabled:opacity-50">
          {busy ? "Signing in…" : "Log in"}
        </button>
      </form>
    </div>
  );
}

function PasswordModal({ user, onClose }: { user: string; onClose: () => void }) {
  const [oldPassword, setOld] = useState("");
  const [newPassword, setNew] = useState("");
  const [message, setMessage] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await api.changePassword(oldPassword, newPassword);
      setMessage(res.message);
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Failed");
    }
  }
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
      <form onSubmit={submit} className="panel w-full max-w-sm space-y-3 p-5">
        <div className="text-sm font-semibold">Change password · {user}</div>
        <input type="password" placeholder="Current password" value={oldPassword} onChange={(e) => setOld(e.target.value)}
          className="w-full rounded border border-hairline bg-canvas px-3 py-2 text-sm" />
        <input type="password" placeholder="New password (6+ characters)" value={newPassword} onChange={(e) => setNew(e.target.value)}
          className="w-full rounded border border-hairline bg-canvas px-3 py-2 text-sm" />
        {message && <div className="text-xs text-slate">{message}</div>}
        <div className="flex gap-2">
          <button type="submit" className="flex-1 rounded border border-hairline px-3 py-2 text-sm hover:border-slate">Update</button>
          <button type="button" onClick={onClose} className="flex-1 rounded border border-hairline px-3 py-2 text-sm hover:border-slate">Close</button>
        </div>
      </form>
    </div>
  );
}

function Chart({ bars }: { bars: Bar[] }) {
  const holder = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!holder.current || bars.length === 0) return;
    const chart = createChart(holder.current, {
      width: holder.current.clientWidth,
      height: 380,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#8B949E" },
      grid: { vertLines: { color: "#1E2636" }, horzLines: { color: "#1E2636" } },
      rightPriceScale: { borderColor: "#1E2636" },
      timeScale: { borderColor: "#1E2636" },
      crosshair: { mode: 0 },
    });
    const candles = chart.addCandlestickSeries({
      upColor: "#16C784", downColor: "#EA3943", borderVisible: false,
      wickUpColor: "#16C784", wickDownColor: "#EA3943",
    });
    candles.setData(bars.map((b) => ({ time: toTime(b.Date), open: b.Open, high: b.High, low: b.Low, close: b.Close })));
    const volume = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "" });
    volume.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    volume.setData(bars.map((b) => ({
      time: toTime(b.Date), value: b.Volume, color: b.Close >= b.Open ? "#16C78455" : "#EA394355",
    })));
    chart.timeScale().fitContent();
    const resize = () => holder.current && chart.applyOptions({ width: holder.current.clientWidth });
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      chart.remove();
    };
  }, [bars]);
  return <div ref={holder} className="panel w-full overflow-hidden p-1" />;
}

function CommandCenter({ market, autoRefresh }: { market: Market; autoRefresh: boolean }) {
  const [watch, setWatch] = useState<string[]>(() => {
    const saved = localStorage.getItem(`sg_watch_${market}`);
    return saved ? (JSON.parse(saved) as string[]) : DEFAULT_WATCH[market];
  });
  const [active, setActive] = useState(watch[0] ?? DEFAULT_WATCH[market][0]);
  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [bars, setBars] = useState<Bar[]>([]);
  const [score, setScore] = useState<Score | null>(null);
  const [drawer, setDrawer] = useState(false);
  const [timeframe, setTimeframe] = useState("1Y");
  const [tick, setTick] = useState(0);
  const [newSymbol, setNewSymbol] = useState("");
  const [query, setQuery] = useState("");
  const [matches, setMatches] = useState<{ symbol: string; name: string }[]>([]);

  useEffect(() => {
    localStorage.setItem(`sg_watch_${market}`, JSON.stringify(watch));
  }, [watch, market]);

  useEffect(() => {
    if (!autoRefresh) return;
    const id = setInterval(() => setTick((t) => t + 1), 60_000);
    return () => clearInterval(id);
  }, [autoRefresh]);

  useEffect(() => {
    api.quotes(Array.from(new Set([...watch, active])), market).then(setQuotes).catch(() => setQuotes([]));
  }, [watch, active, market, tick]);

  useEffect(() => {
    const [period, interval] = (market === "NGX" ? NGX_TIMEFRAMES : TIMEFRAMES)[timeframe];
    api.history(active, market, period, interval).then(setBars).catch(() => setBars([]));
    api.score(active, market).then(setScore).catch(() => setScore(null));
  }, [active, market, timeframe, tick]);

  useEffect(() => {
    if (!query) { setMatches([]); return; }
    api.search(query, market).then(setMatches).catch(() => setMatches([]));
  }, [query, market]);

  const quote = quotes.find((q) => q.Ticker === active);

  function addSymbol() {
    const sym = newSymbol.trim().toUpperCase();
    if (sym && !watch.includes(sym)) setWatch([...watch, sym]);
    setNewSymbol("");
  }

  return (
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-[7fr_3fr]">
      <section className="order-2 space-y-3 lg:order-1">
        <div className="relative">
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search ticker or company  ·  e.g. DANGCEM, Zenith, AAPL"
            className="w-full rounded border border-hairline bg-surface px-3 py-2 text-sm outline-none focus:border-slate" />
          {matches.length > 0 && (
            <div className="panel absolute z-20 mt-1 w-full overflow-hidden">
              {matches.map((m) => (
                <button key={m.symbol} onClick={() => { setActive(m.symbol); setQuery(""); if (!watch.includes(m.symbol)) setWatch([...watch, m.symbol]); }}
                  className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-canvas">
                  <span className="num">{m.symbol}</span><span className="truncate text-xs text-slate">{m.name}</span>
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-baseline gap-3">
          <span className="text-xl font-bold">{active}</span>
          <span className="num text-lg">{price(quote?.Price, market)}</span>
          <span className={`num text-sm ${deltaColor(quote?.["Change %"])}`}>{pct(quote?.["Change %"])}</span>
          {score && <span className={`rounded px-2 py-0.5 text-xs font-bold ${score.label === "BUY" ? "bg-up/20 text-up" : score.label === "SELL" ? "bg-down/20 text-down" : "bg-[#F5C542]/20 text-[#F5C542]"}`}>{score.label}</span>}
        </div>

        <div className="flex gap-1">
          {Object.keys(market === "NGX" ? NGX_TIMEFRAMES : TIMEFRAMES).map((tf) => (
            <button key={tf} onClick={() => setTimeframe(tf)}
              className={`min-h-[36px] rounded border px-3 text-xs font-semibold ${timeframe === tf ? "border-slate bg-surface text-[#E6EAF2]" : "border-hairline text-slate hover:border-slate"}`}>
              {tf}
            </button>
          ))}
        </div>

        <Chart bars={bars} />

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-4">
          <Tile label="God Score" value={score ? `${score.score.toFixed(1)}/100` : "—"} onClick={() => setDrawer(true)} hint="Click for the full factor breakdown" />
          <Tile label="Volume" value={quote?.Volume ? quote.Volume.toLocaleString() : "—"} />
          <Tile label="Day Range" value={`${price(quote?.["Day Low"], market)} – ${price(quote?.["Day High"], market)}`} />
          <Tile label="52W Range" value={`${price(quote?.["52W Low"], market)} – ${price(quote?.["52W High"], market)}`} />
        </div>

        {drawer && score && (
          <div className="panel space-y-2 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate">God Score breakdown · {active}</span>
              <button onClick={() => setDrawer(false)} className="text-xs text-slate hover:text-[#E6EAF2]">close ✕</button>
            </div>
            <table className="w-full text-xs">
              <thead><tr className="text-left text-slate"><th className="py-1">Factor</th><th>Reading</th><th className="num">Score</th><th className="num">Weight</th><th className="num">Contribution</th></tr></thead>
              <tbody>
                {score.factors.map((f) => (
                  <tr key={f.Factor} className="border-t border-hairline">
                    <td className="py-1 font-semibold">{f.Factor}</td>
                    <td className="text-slate">{f.Reading}</td>
                    <td className={`num ${deltaColor(f.Score)}`}>{f.Score.toFixed(2)}</td>
                    <td className="num text-slate">{f.Weight.toFixed(2)}</td>
                    <td className={`num ${deltaColor(f.Contribution)}`}>{f.Contribution.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <div className="text-[11px] text-slate">Each factor is a causal indicator reading in [−1, +1] times its persona weight; the weighted sum sets the score (50 = neutral).</div>
          </div>
        )}
      </section>

      <aside className="order-1 space-y-2 lg:order-2">
        <div className="text-[11px] uppercase tracking-wider text-slate">Watchlist</div>
        <div className="flex gap-1">
          <input value={newSymbol} onChange={(e) => setNewSymbol(e.target.value)} onKeyDown={(e) => e.key === "Enter" && addSymbol()}
            placeholder="+ Add symbol" className="min-w-0 flex-1 rounded border border-hairline bg-surface px-2 py-2 text-xs outline-none focus:border-slate" />
          <button onClick={addSymbol} className="min-h-[44px] rounded border border-hairline px-3 text-xs hover:border-slate">Add</button>
        </div>
        <div className="panel overflow-hidden">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-surface text-left text-slate">
              <tr><th className="px-2 py-2">Symbol</th><th className="num">Last</th><th className="num">Chg %</th><th className="num">Vol</th><th /></tr>
            </thead>
            <tbody>
              {quotes.map((q) => (
                <tr key={q.Ticker} onClick={() => setActive(q.Ticker)}
                  className={`cursor-pointer border-t border-hairline hover:bg-canvas ${q.Ticker === active ? "bg-canvas" : ""}`}>
                  <td className="px-2 py-2 font-semibold">{q.Ticker}</td>
                  <td className="num px-2 py-2 text-right">{fmt(q.Price)}</td>
                  <td className={`num px-2 py-2 text-right ${deltaColor(q["Change %"])}`}>{pct(q["Change %"])}</td>
                  <td className="num px-2 py-2 text-right text-slate">{q.Volume ? q.Volume.toLocaleString() : "—"}</td>
                  <td className="px-1">
                    <button onClick={(e) => { e.stopPropagation(); setWatch(watch.filter((w) => w !== q.Ticker)); }}
                      className="px-2 text-slate hover:text-down" title="Remove">✕</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </aside>
    </div>
  );
}

function AlertsView({ market }: { market: Market }) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [evaluated, setEvaluated] = useState<EvaluatedAlert[]>([]);
  const [form, setForm] = useState<Alert>({ market, ticker: "DANGCEM", condition: "Price above", threshold: 1000, note: "" });
  const fired = useRef<Set<string>>(new Set());

  const load = useCallback(() => {
    api.alerts().then(setAlerts).catch(() => setAlerts([]));
  }, []);
  useEffect(load, [load]);

  async function evaluate() {
    const results = await api.evaluateAlerts();
    setEvaluated(results);
    if (!("Notification" in window)) return;
    if (Notification.permission === "default") await Notification.requestPermission();
    if (Notification.permission !== "granted") return;
    for (const r of results.filter((x) => x.hit)) {
      const key = `${r.ticker}|${r.condition}|${r.threshold}`;
      if (fired.current.has(key)) continue;
      fired.current.add(key);
      new Notification(`${r.ticker}: ${r.condition} ${r.threshold}`, { body: `Now ${fmt(r.current)}`, tag: key });
    }
  }

  return (
    <div className="space-y-3">
      <div className="text-[11px] uppercase tracking-wider text-slate">Alerts · checked against real quotes</div>
      <div className="panel grid grid-cols-2 gap-2 p-3 md:grid-cols-5">
        <input value={form.ticker} onChange={(e) => setForm({ ...form, ticker: e.target.value.toUpperCase() })}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm" placeholder="Ticker" />
        <select value={form.condition} onChange={(e) => setForm({ ...form, condition: e.target.value })}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          {["Price above", "Price below", "God score above", "God score below"].map((c) => <option key={c}>{c}</option>)}
        </select>
        <input type="number" value={form.threshold} onChange={(e) => setForm({ ...form, threshold: Number(e.target.value) })}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <input value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm" placeholder="Note" />
        <button onClick={async () => { await api.addAlert(form); load(); }}
          className="min-h-[44px] rounded border border-hairline px-3 text-sm hover:border-slate">Add alert</button>
      </div>
      <button onClick={evaluate} className="min-h-[44px] rounded border border-hairline px-4 text-sm hover:border-slate">Evaluate now + notify</button>
      <div className="panel overflow-hidden">
        <table className="w-full text-xs">
          <thead className="bg-surface text-left text-slate"><tr><th className="px-3 py-2">Ticker</th><th>Condition</th><th className="num">Threshold</th><th className="num">Current</th><th>Status</th><th /></tr></thead>
          <tbody>
            {(evaluated.length ? evaluated : alerts.map((a) => ({ ...a, current: null, hit: false }))).map((a, i) => (
              <tr key={i} className="border-t border-hairline">
                <td className="px-3 py-2 font-semibold">{a.ticker}</td>
                <td>{a.condition}</td>
                <td className="num">{fmt(a.threshold)}</td>
                <td className="num">{fmt(a.current)}</td>
                <td className={a.hit ? "text-up" : "text-slate"}>{a.hit ? "🔔 TRIGGERED" : "waiting"}</td>
                <td className="px-2">
                  <button onClick={async () => { await api.deleteAlert(i); setEvaluated([]); load(); }}
                    className="text-slate hover:text-down">✕</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function CurrencyView() {
  const [fx, setFx] = useState<{ usd_ngn: number | null; rates: Record<string, number> } | null>(null);
  const [inflation, setInflation] = useState<{ year: number; inflation: number }[]>([]);
  const [amount, setAmount] = useState(100000);
  useEffect(() => {
    api.fx().then(setFx).catch(() => setFx(null));
    api.inflation("NG").then((d) => setInflation(d.series)).catch(() => setInflation([]));
  }, []);
  const rate = fx?.usd_ngn ?? null;
  return (
    <div className="space-y-3">
      <div className="text-[11px] uppercase tracking-wider text-slate">Currency & Inflation · real rates</div>
      <div className="panel space-y-3 p-4">
        <div className="text-sm">1 USD = <span className="num font-semibold">{rate ? `₦${fmt(rate)}` : "—"}</span> <span className="text-xs text-slate">(Yahoo NGN=X)</span></div>
        <input type="number" value={amount} onChange={(e) => setAmount(Number(e.target.value))}
          className="w-full max-w-xs rounded border border-hairline bg-canvas px-3 py-2 text-sm" />
        <div className="num text-sm">₦{fmt(amount, 0)} ≈ {rate ? `$${fmt(amount / rate)}` : "—"}</div>
      </div>
      <div className="panel p-4">
        <div className="mb-2 text-xs uppercase tracking-wider text-slate">Nigeria CPI inflation (World Bank, % per year)</div>
        <div className="space-y-1">
          {inflation.slice(-8).map((point) => (
            <div key={point.year} className="flex items-center gap-2 text-xs">
              <span className="num w-10 text-slate">{point.year}</span>
              <div className="h-3 rounded-sm bg-down/70" style={{ width: `${Math.min(point.inflation * 4, 100)}%` }} />
              <span className="num">{fmt(point.inflation, 1)}</span>
            </div>
          ))}
        </div>
        <div className="mt-2 text-[11px] text-slate">
          Inflation erodes cash: ₦{fmt(amount, 0)} at 23% a year is worth ≈₦{fmt(amount / 1.23 ** 5, 0)} in
          purchasing power after 5 years.
        </div>
      </div>
    </div>
  );
}

type InstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: string }>;
};

function InstallButton({ promptEvent, onInstall, className }: {
  promptEvent: InstallPromptEvent | null;
  onInstall: () => void;
  className: string;
}) {
  if (!promptEvent) return null;
  return (
    <button type="button" onClick={onInstall} className={className}>
      ⬇ Install App
    </button>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(hasToken());
  const [route, setRoute] = useState<Route>("Command Center");
  const [market, setMarket] = useState<Market>("US");
  const [clock, setClock] = useState<Clock | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [user, setUser] = useState("ofibia");
  const [showPassword, setShowPassword] = useState(false);
  const [palette, setPalette] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState("");
  const [installPrompt, setInstallPrompt] = useState<InstallPromptEvent | null>(null);

  useEffect(() => {
    if (window.matchMedia("(display-mode: standalone)").matches) return;
    const onPrompt = (event: Event) => {
      event.preventDefault();
      setInstallPrompt(event as InstallPromptEvent);
    };
    const onInstalled = () => setInstallPrompt(null);
    window.addEventListener("beforeinstallprompt", onPrompt);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onPrompt);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  async function installApp() {
    if (!installPrompt) return;
    await installPrompt.prompt();
    try {
      await installPrompt.userChoice;
    } catch {
      // user dismissed the prompt; keep the button available next visit
    }
    setInstallPrompt(null);
  }

  useEffect(() => {
    const unauthorized = () => setAuthed(false);
    window.addEventListener("sg-unauthorized", unauthorized);
    return () => window.removeEventListener("sg-unauthorized", unauthorized);
  }, []);

  useEffect(() => {
    if (!authed) return;
    api.me().then((me) => setUser(me.user)).catch(() => undefined);
  }, [authed]);

  useEffect(() => {
    const load = () => api.clock(market).then(setClock).catch(() => setClock(null));
    load();
    const id = setInterval(load, 60_000);
    return () => clearInterval(id);
  }, [market]);

  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.ctrlKey && e.key.toLowerCase() === "k") || (e.key === "/" && !(e.target instanceof HTMLInputElement))) {
        e.preventDefault();
        setPalette((open) => !open);
      }
      if (e.key === "Escape") setPalette(false);
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  if (!authed) return <Login onDone={() => setAuthed(true)} />;

  const isOpen = clock?.status === "REGULAR SESSION OPEN";
  const paletteRoutes = ROUTES.filter((r) => r.toLowerCase().includes(paletteQuery.toLowerCase()));

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="hidden w-52 shrink-0 flex-col border-r border-hairline bg-surface p-3 md:flex">
        <div className="mb-4 text-sm font-bold">👑 Stock God</div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto">
          {ROUTES.map((r) => (
            <button key={r} onClick={() => setRoute(r)}
              className={`w-full rounded px-2 py-1.5 text-left text-xs ${route === r ? "bg-canvas font-semibold text-[#E6EAF2]" : "text-slate hover:text-[#E6EAF2]"}`}>
              {r}
            </button>
          ))}
        </nav>
        <div className="mt-3 space-y-2 border-t border-hairline pt-3">
          <InstallButton promptEvent={installPrompt} onInstall={installApp}
            className="min-h-[36px] w-full rounded border border-hairline px-2 py-1.5 text-xs hover:border-slate" />
          <select value={market} onChange={(e) => setMarket(e.target.value as Market)}
            className="w-full rounded border border-hairline bg-canvas px-2 py-1.5 text-xs">
            <option value="US">🇺🇸 US / Global (Yahoo Finance)</option>
            <option value="NGX">🇳🇬 Nigeria (NGX / Lagos)</option>
          </select>
          <button onClick={() => setShowPassword(true)} className="block w-full text-left text-xs text-slate hover:text-[#E6EAF2]">{user} · Change password</button>
          <button onClick={() => { setToken(null); setAuthed(false); }} className="block text-xs text-slate hover:text-down">Log out</button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center gap-2 border-b border-hairline px-3 py-2">
          <button onClick={() => setPalette(true)} className="flex-1 min-w-[180px] rounded border border-hairline bg-surface px-3 py-2 text-left text-xs text-slate hover:border-slate">
            Search commands or tickers… <span className="float-right rounded border border-hairline px-1">Ctrl K</span>
          </button>
          <span className={`num flex items-center gap-1 text-[11px] font-bold ${isOpen ? "text-up" : "text-down"}`}>
            <span className={`inline-block h-1.5 w-1.5 rounded-full ${isOpen ? "bg-up" : "bg-down"}`} />
            MARKET {isOpen ? "OPEN" : "CLOSED"}
          </span>
          <span className="num text-xs">{clock?.time_local ?? "—"}</span>
          <label className="flex items-center gap-1 text-[11px] text-slate">
            <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} />
            Auto-refresh: 60s
          </label>
        </header>

        <main className="min-w-0 flex-1 p-3 pb-24 md:pb-3">
          {route === "Command Center" && <CommandCenter market={market} autoRefresh={autoRefresh} />}
          {route === "Alerts" && <AlertsView market={market} />}
          {route === "Currency Inflation" && <CurrencyView />}
          {route === "Portfolio" && <PortfolioView />}
          {route === "Backtester" && <BacktesterView />}
          {route === "Compare" && <CompareView />}
          {route === "NGX Picks" && <NgxPicksView />}
          {route === "AI Advisor" && <AiAdvisorView market={market} />}
          {route === "Deep Dive" && <DeepDiveView market={market} />}
          {route === "Data Explorer" && <DataExplorerView market={market} />}
          {route === "Travel Fund" && <TravelFundView />}
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-40 flex border-t border-hairline bg-surface md:hidden">
        {(["Command Center", "Portfolio", "Alerts"] as Route[]).map((r) => (
          <button key={r} onClick={() => setRoute(r)}
            className={`min-h-[56px] flex-1 text-[10px] ${route === r ? "text-[#E6EAF2]" : "text-slate"}`}>
            {r.split(" ")[0]}
          </button>
        ))}
        <button onClick={() => setMoreOpen(true)} className="min-h-[56px] flex-1 text-[10px] text-slate">
          More
        </button>
      </nav>

      {moreOpen && (
        <div className="fixed inset-0 z-50 md:hidden" onClick={() => setMoreOpen(false)}>
          <div className="absolute inset-0 bg-black/60" />
          <div className="slide-up safe-bottom absolute inset-x-0 bottom-0 max-h-[80vh] overflow-y-auto rounded-t-xl border-t border-hairline bg-surface p-4"
            onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs uppercase tracking-wider text-slate">All views</span>
              <button onClick={() => setMoreOpen(false)} className="min-h-[44px] px-3 text-sm text-slate">✕</button>
            </div>
            <div className="grid grid-cols-2 gap-1">
              {ROUTES.map((r) => (
                <button key={r} onClick={() => { setRoute(r); setMoreOpen(false); }}
                  className={`min-h-[44px] truncate rounded px-2 text-left text-xs ${route === r ? "bg-canvas font-semibold text-[#E6EAF2]" : "text-slate"}`}>
                  {r}
                </button>
              ))}
            </div>
            <div className="mt-3 space-y-2 border-t border-hairline pt-3">
              <select value={market} onChange={(e) => setMarket(e.target.value as Market)}
                className="min-h-[44px] w-full rounded border border-hairline bg-canvas px-2 text-xs">
                <option value="US">🇺🇸 US / Global (Yahoo Finance)</option>
                <option value="NGX">🇳🇬 Nigeria (NGX / Lagos)</option>
              </select>
              <InstallButton promptEvent={installPrompt} onInstall={installApp}
                className="min-h-[44px] w-full rounded border border-hairline text-xs hover:border-slate" />
              <div className="flex gap-2">
                <button onClick={() => { setShowPassword(true); setMoreOpen(false); }}
                  className="min-h-[44px] flex-1 rounded border border-hairline text-xs">
                  {user} · Change password
                </button>
                <button onClick={() => { setToken(null); setAuthed(false); }}
                  className="min-h-[44px] flex-1 rounded border border-hairline text-xs text-down">
                  Log out
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {palette && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 pt-24 px-4" onClick={() => setPalette(false)}>
          <div className="panel w-full max-w-lg overflow-hidden" onClick={(e) => e.stopPropagation()}>
            <input autoFocus value={paletteQuery} onChange={(e) => setPaletteQuery(e.target.value)}
              placeholder="Jump to a view…" className="w-full border-b border-hairline bg-transparent px-4 py-3 text-sm outline-none" />
            <div className="max-h-72 overflow-y-auto">
              {paletteRoutes.map((r) => (
                <button key={r} onClick={() => { setRoute(r); setPalette(false); setPaletteQuery(""); }}
                  className="block w-full px-4 py-2 text-left text-sm hover:bg-canvas">{r}</button>
              ))}
            </div>
          </div>
        </div>
      )}

      {showPassword && <PasswordModal user={user} onClose={() => setShowPassword(false)} />}
    </div>
  );
}
