import { useEffect, useState } from "react";
import { ColorType, createChart } from "lightweight-charts";
import { api, type Market } from "../api/client";

const SYM: Record<string, string> = { US: "$", NGX: "₦" };
const money = (value: number, market: string) =>
  `${SYM[market] ?? ""}${value.toLocaleString("en-US", { maximumFractionDigits: 2 })}`;
const pct = (value: number) => `${value >= 0 ? "+" : ""}${value.toFixed(2)}%`;

type LineSeries = { name: string; color: string; data: { time: string; value: number }[] };

function LineChart({ series, height = 260 }: { series: LineSeries[]; height?: number }) {
  const [holder, setHolder] = useState<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!holder || series.every((s) => s.data.length === 0)) return;
    const chart = createChart(holder, {
      width: holder.clientWidth, height,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: "#8B949E" },
      grid: { vertLines: { color: "#1E2636" }, horzLines: { color: "#1E2636" } },
      rightPriceScale: { borderColor: "#1E2636" }, timeScale: { borderColor: "#1E2636" },
    });
    for (const s of series) {
      const line = chart.addLineSeries({ color: s.color, lineWidth: 2, title: s.name });
      line.setData(s.data);
    }
    chart.timeScale().fitContent();
    const resize = () => chart.applyOptions({ width: holder.clientWidth });
    window.addEventListener("resize", resize);
    return () => { window.removeEventListener("resize", resize); chart.remove(); };
  }, [holder, series, height]);
  return <div ref={setHolder} className="panel w-full overflow-hidden p-1" />;
}

function SectionTitle({ children }: { children: string }) {
  return <div className="text-[11px] uppercase tracking-wider text-slate">{children}</div>;
}

// ---------------------------------------------------------------- Portfolio
export function PortfolioView() {
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [prices, setPrices] = useState<Record<string, number>>({});
  const [rate, setRate] = useState<number | null>(null);
  const [usd, setUsd] = useState(false);
  const [form, setForm] = useState({ market: "NGX" as Market, ticker: "", shares: 10, avg_cost: 100 });

  const load = () => api.portfolio().then(setRows).catch(() => setRows([]));
  useEffect(() => { load(); }, []);
  useEffect(() => { api.fx().then((f) => setRate(f.usd_ngn)).catch(() => setRate(null)); }, []);
  useEffect(() => {
    const byMarket: Partial<Record<Market, string[]>> = {};
    for (const r of rows) {
      const m = String(r.Market || "US") as Market;
      (byMarket[m] ??= []).push(String(r.Ticker));
    }
    for (const m of Object.keys(byMarket) as Market[]) {
      api.quotes(byMarket[m] ?? [], m)
        .then((q) => setPrices((old) => ({ ...old, ...Object.fromEntries(q.map((x) => [x.Ticker, x.Price])) })))
        .catch(() => undefined);
    }
  }, [rows]);

  const convert = (value: number, market: string) => {
    if (!usd) return market === "NGX" ? value : rate ? value * rate : value;
    return market === "NGX" ? (rate ? value / rate : value) : value;
  };
  const display = usd ? "US" : "NGX";
  const valued = rows.map((r) => {
    const shares = Number(r.Shares);
    const price = prices[String(r.Ticker)] ?? Number(r["Avg Cost"]);
    const rowMarket = String(r.Market || "US");
    return {
      ticker: String(r.Ticker), market: rowMarket, avgCost: Number(r["Avg Cost"]),
      shares, price,
      value: convert(shares * price, rowMarket),
      pnl: convert(shares * (price - Number(r["Avg Cost"])), rowMarket),
    };
  });
  const total = valued.reduce((sum, r) => sum + r.value, 0);
  const totalPnl = valued.reduce((sum, r) => sum + r.pnl, 0);

  return (
    <div className="space-y-3">
      <SectionTitle>Portfolio · real quotes, per-user storage</SectionTitle>
      <div className="panel flex flex-wrap items-center gap-3 p-3 text-sm">
        <span>Value <span className="num font-semibold">{money(total, display)}</span></span>
        <span className={totalPnl >= 0 ? "text-up" : "text-down"}>
          P&L <span className="num">{money(totalPnl, display)}</span>
        </span>
        <label className="flex items-center gap-1 text-xs text-slate">
          <input type="checkbox" checked={usd} onChange={(e) => setUsd(e.target.checked)} /> Show in USD
        </label>
        {rate && <span className="num text-[11px] text-slate">₦{rate.toFixed(2)}/$</span>}
      </div>
      <div className="panel flex flex-wrap gap-2 p-3">
        <select value={form.market} onChange={(e) => setForm({ ...form, market: e.target.value as Market })}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          <option value="NGX">NGX</option><option value="US">US</option>
        </select>
        <input value={form.ticker} onChange={(e) => setForm({ ...form, ticker: e.target.value.toUpperCase() })}
          placeholder="Ticker" className="w-28 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <input type="number" value={form.shares} onChange={(e) => setForm({ ...form, shares: Number(e.target.value) })}
          className="w-24 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <input type="number" value={form.avg_cost} onChange={(e) => setForm({ ...form, avg_cost: Number(e.target.value) })}
          className="w-28 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <button onClick={async () => { if (form.ticker) { await api.addPosition(form); load(); } }}
          className="min-h-[44px] rounded border border-hairline px-4 text-sm hover:border-slate">Add position</button>
      </div>
      <div className="panel overflow-hidden">
        <table className="w-full text-xs">
          <thead className="bg-surface text-left text-slate">
            <tr><th className="px-3 py-2">Ticker</th><th>Market</th><th className="num">Shares</th>
              <th className="num">Avg Cost</th><th className="num">Price</th><th className="num">Value</th>
              <th className="num">P&L</th><th /></tr>
          </thead>
          <tbody>
            {valued.map((r, i) => (
              <tr key={i} className="border-t border-hairline">
                <td className="px-3 py-2 font-semibold">{r.ticker}</td>
                <td>{r.market}</td>
                <td className="num text-right">{r.shares}</td>
                <td className="num text-right">{money(r.avgCost, r.market)}</td>
                <td className="num text-right">{money(r.price, r.market)}</td>
                <td className="num text-right">{money(r.value, display)}</td>
                <td className={`num text-right ${r.pnl >= 0 ? "text-up" : "text-down"}`}>{money(r.pnl, display)}</td>
                <td className="px-2 text-right">
                  <button onClick={async () => { await api.deletePosition(i); load(); }}
                    className="text-slate hover:text-down">✕</button>
                </td>
              </tr>
            ))}
            {valued.length === 0 && <tr><td colSpan={8} className="px-3 py-4 text-slate">No positions yet.</td></tr>}
          </tbody>
        </table>
      </div>
      {total > 0 && (
        <div className="panel space-y-1 p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate">Allocation</div>
          {valued.sort((x, y) => y.value - x.value).map((r, i) => (
            <div key={i} className="flex items-center gap-2 text-xs">
              <span className="w-20 truncate">{r.ticker}</span>
              <div className="h-2 rounded-sm bg-up/70" style={{ width: `${(r.value / total) * 100}%` }} />
              <span className="num text-slate">{((r.value / total) * 100).toFixed(1)}%</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Backtester
type BacktestResult = {
  strategy: string;
  metrics: Record<string, number>;
  trades: Record<string, unknown>[];
  equity: { date: string; value: number }[];
  benchmark: { date: string; value: number }[];
};

export function BacktesterView() {
  const [market, setMarket] = useState<Market>("NGX");
  const [symbol, setSymbol] = useState("DANGCEM");
  const [strategy, setStrategy] = useState("SMA Crossover");
  const [capital, setCapital] = useState(100000);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [error, setError] = useState("");

  async function run() {
    setError("");
    try {
      const data = await fetch(
        `http://localhost:8000/api/backtest/${symbol}?market=${market}&strategy=${encodeURIComponent(strategy)}&capital=${capital}`,
      ).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))));
      setResult(data as BacktestResult);
    } catch (e) {
      setResult(null);
      setError(e instanceof Error ? e.message : "Backtest failed");
    }
  }

  const m = result?.metrics ?? {};
  const stats: [string, string][] = [
    ["Total return", m.total_return_pct !== undefined ? pct(m.total_return_pct) : "—"],
    ["Buy & hold", m.benchmark_return_pct !== undefined ? pct(m.benchmark_return_pct) : "—"],
    ["CAGR", m.cagr_pct !== undefined ? pct(m.cagr_pct) : "—"],
    ["Sharpe", m.sharpe !== undefined ? m.sharpe.toFixed(2) : "—"],
    ["Max drawdown", m.max_drawdown_pct !== undefined ? pct(m.max_drawdown_pct) : "—"],
    ["Win rate", m.win_rate_pct !== undefined ? `${m.win_rate_pct.toFixed(1)}%` : "—"],
    ["Trades", m.num_trades !== undefined ? String(m.num_trades) : "—"],
    ["Profit factor", m.profit_factor !== undefined ? m.profit_factor.toFixed(2) : "—"],
  ];

  return (
    <div className="space-y-3">
      <SectionTitle>Backtester · causal engine on real bars</SectionTitle>
      <div className="panel flex flex-wrap gap-2 p-3">
        <select value={market} onChange={(e) => setMarket(e.target.value as Market)}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          <option value="NGX">NGX</option><option value="US">US</option>
        </select>
        <input value={symbol} onChange={(e) => setSymbol(e.target.value.toUpperCase())}
          className="w-32 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <select value={strategy} onChange={(e) => setStrategy(e.target.value)}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          {["AI Score", "SMA Crossover", "RSI Reversion", "MACD", "Buy & Hold"].map((s) => <option key={s}>{s}</option>)}
        </select>
        <input type="number" value={capital} onChange={(e) => setCapital(Number(e.target.value))}
          className="w-32 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <button onClick={run} className="min-h-[44px] rounded border border-hairline px-4 text-sm hover:border-slate">Run</button>
      </div>
      {error && <div className="text-xs text-down">{error}</div>}
      {result && (
        <>
          <LineChart series={[
            { name: "Strategy", color: "#F5C542", data: result.equity.map((p) => ({ time: p.date.slice(0, 10), value: p.value })) },
            { name: "Buy & hold", color: "#5AA9FF", data: result.benchmark.map((p) => ({ time: p.date.slice(0, 10), value: p.value })) },
          ]} />
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {stats.map(([label, value]) => (
              <div key={label} className="panel px-3 py-2">
                <div className="text-[10px] uppercase tracking-wider text-slate">{label}</div>
                <div className="num text-sm font-semibold">{value}</div>
              </div>
            ))}
          </div>
          <div className="panel overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-surface text-left text-slate">
                <tr><th className="px-3 py-2">Entry</th><th>Exit</th><th className="num">Return %</th><th className="num">P&L</th></tr>
              </thead>
              <tbody>
                {result.trades.slice(0, 25).map((t, i) => (
                  <tr key={i} className="border-t border-hairline">
                    <td className="px-3 py-1.5">{String(t["Entry Date"])}</td>
                    <td>{String(t["Exit Date"])}</td>
                    <td className={`num text-right ${Number(t["Return %"]) >= 0 ? "text-up" : "text-down"}`}>{String(t["Return %"])}</td>
                    <td className="num pr-3 text-right">{String(t["P&L ($)"])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Compare
export function CompareView() {
  const [a, setA] = useState("AAPL");
  const [ma, setMa] = useState<Market>("US");
  const [b, setB] = useState("DANGCEM");
  const [mb, setMb] = useState<Market>("NGX");
  const [period, setPeriod] = useState("2y");
  const [result, setResult] = useState<Awaited<ReturnType<typeof api.compare>> | null>(null);
  const [error, setError] = useState("");

  async function run() {
    setError("");
    try {
      setResult(await api.compare(a, b, ma, mb, period));
    } catch (e) {
      setResult(null);
      setError(e instanceof Error ? e.message : "Compare failed");
    }
  }
  useEffect(() => { run(); /* eslint-disable-line react-hooks/exhaustive-deps */ }, []);

  return (
    <div className="space-y-3">
      <SectionTitle>Compare · currency-neutral (both start at 100)</SectionTitle>
      <div className="panel flex flex-wrap gap-2 p-3">
        <input value={a} onChange={(e) => setA(e.target.value.toUpperCase())} className="w-28 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <select value={ma} onChange={(e) => setMa(e.target.value as Market)} className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          <option value="US">US</option><option value="NGX">NGX</option>
        </select>
        <span className="self-center text-slate">vs</span>
        <input value={b} onChange={(e) => setB(e.target.value.toUpperCase())} className="w-28 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <select value={mb} onChange={(e) => setMb(e.target.value as Market)} className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          <option value="NGX">NGX</option><option value="US">US</option>
        </select>
        <select value={period} onChange={(e) => setPeriod(e.target.value)} className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          {["1y", "2y", "5y"].map((p) => <option key={p}>{p}</option>)}
        </select>
        <button onClick={run} className="min-h-[44px] rounded border border-hairline px-4 text-sm hover:border-slate">Compare</button>
      </div>
      {error && <div className="text-xs text-down">{error}</div>}
      {result && (
        <>
          <LineChart series={[
            { name: result.a.symbol, color: "#F5C542", data: result.series.map((p) => ({ time: p.date, value: p.a })) },
            { name: result.b.symbol, color: "#16C784", data: result.series.map((p) => ({ time: p.date, value: p.b })) },
          ]} />
          <div className="panel overflow-hidden">
            <table className="w-full text-xs">
              <thead className="bg-surface text-left text-slate">
                <tr><th className="px-3 py-2">Metric</th><th className="num">{result.a.symbol} ({result.a.market})</th><th className="num">{result.b.symbol} ({result.b.market})</th></tr>
              </thead>
              <tbody>
                {([
                  ["Sessions", String(result.a.sessions), String(result.b.sessions)],
                  ["Total return", pct(result.a.total_return_pct), pct(result.b.total_return_pct)],
                  ["CAGR", pct(result.a.cagr_pct), pct(result.b.cagr_pct)],
                  ["Volatility", pct(result.a.vol_pct), pct(result.b.vol_pct)],
                  ["Max drawdown", pct(result.a.max_dd_pct), pct(result.b.max_dd_pct)],
                ] as [string, string, string][]).map(([label, x, y]) => (
                  <tr key={label} className="border-t border-hairline">
                    <td className="px-3 py-1.5">{label}</td><td className="num text-right">{x}</td><td className="num pr-3 text-right">{y}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- NGX Picks
export function NgxPicksView() {
  const [rows, setRows] = useState<{ Symbol: string; Name: string; MarketCap: number | null; Price: number | null }[]>([]);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [tab, setTab] = useState<"Dividends" | "News">("Dividends");
  const [dividends, setDividends] = useState<Awaited<ReturnType<typeof api.ngxDividends>> | null>(null);
  const [news, setNews] = useState<Awaited<ReturnType<typeof api.ngxNews>>>([]);

  useEffect(() => { api.universe().then(setRows).catch(() => setRows([])); }, []);
  useEffect(() => {
    if (!selected) return;
    setDividends(null);
    setNews([]);
    api.ngxDividends(selected).then(setDividends).catch(() => setDividends(null));
    api.ngxNews(selected).then(setNews).catch(() => setNews([]));
  }, [selected]);

  const filtered = rows.filter((r) =>
    `${r.Symbol} ${r.Name}`.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <div className="space-y-3">
      <SectionTitle>NGX Picks · all listed companies</SectionTitle>
      <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search company or symbol…"
        className="w-full rounded border border-hairline bg-surface px-3 py-2 text-sm outline-none focus:border-slate" />
      <div className="panel max-h-80 overflow-y-auto">
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-surface text-left text-slate">
            <tr><th className="px-3 py-2">Symbol</th><th>Company</th><th className="num">Market cap</th><th className="num">Price</th></tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={r.Symbol} onClick={() => setSelected(r.Symbol)}
                className={`cursor-pointer border-t border-hairline hover:bg-canvas ${selected === r.Symbol ? "bg-canvas" : ""}`}>
                <td className="px-3 py-1.5 font-semibold">{r.Symbol}</td>
                <td className="max-w-[220px] truncate">{r.Name}</td>
                <td className="num text-right">{r.MarketCap ? `₦${(r.MarketCap / 1e12).toFixed(2)}T` : "—"}</td>
                <td className="num pr-3 text-right">{r.Price ? `₦${r.Price.toLocaleString()}` : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {selected && (
        <div className="panel space-y-2 p-3">
          <div className="flex items-center gap-3">
            <span className="text-sm font-bold">{selected}</span>
            {(["Dividends", "News"] as const).map((t) => (
              <button key={t} onClick={() => setTab(t)}
                className={`rounded px-2 py-1 text-xs ${tab === t ? "bg-canvas font-semibold" : "text-slate hover:text-[#E6EAF2]"}`}>{t}</button>
            ))}
          </div>
          {tab === "Dividends" && (
            dividends ? (
              <div className="space-y-1 text-xs">
                <div className="text-slate">
                  Annual {dividends.annual ? `₦${dividends.annual}` : "—"} · yield {dividends.yield_pct ? `${dividends.yield_pct}%` : "—"} · {dividends.frequency ?? "—"}
                </div>
                <table className="w-full">
                  <thead className="text-left text-slate"><tr><th>Ex-date</th><th className="num">Amount</th></tr></thead>
                  <tbody>
                    {dividends.history.map((row, i) => (
                      <tr key={i} className="border-t border-hairline">
                        <td className="py-1">{String(row["Ex-Date"])}</td>
                        <td className="num text-right">₦{Number(row.Amount).toLocaleString()}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <div className="text-xs text-slate">Loading dividends…</div>
          )}
          {tab === "News" && (
            <ul className="space-y-1 text-xs">
              {news.length === 0 && <li className="text-slate">No headlines returned.</li>}
              {news.map((n, i) => (
                <li key={i} className="border-t border-hairline py-1">
                  <a href={n.link} target="_blank" rel="noreferrer" className="hover:underline">{n.title}</a>
                  <span className="ml-2 text-slate">{n.publisher} · {n.when}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
