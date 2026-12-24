import { useEffect, useState } from "react";
import { api, type Market, type Score } from "../api/client";

const SYM: Record<string, string> = { US: "$", NGX: "₦" };
const money = (v: number | null | undefined, market: string, digits = 2) =>
  v === null || v === undefined ? "—" : `${SYM[market] ?? ""}${v.toLocaleString("en-US", { maximumFractionDigits: digits })}`;
const pct = (v: number) => `${v >= 0 ? "+" : ""}${v.toFixed(2)}%`;
const Field = ({ label, value }: { label: string; value: string }) => (
  <div className="panel px-3 py-2">
    <div className="text-[10px] uppercase tracking-wider text-slate">{label}</div>
    <div className="num truncate text-sm font-semibold">{value}</div>
  </div>
);
const Title = ({ children }: { children: string }) => (
  <div className="text-[11px] uppercase tracking-wider text-slate">{children}</div>
);

// ---------------------------------------------------------------- Deep Dive
export function DeepDiveView({ market }: { market: Market }) {
  const [ticker, setTicker] = useState(market === "NGX" ? "DANGCEM" : "AAPL");
  const [score, setScore] = useState<Score | null>(null);
  const [fund, setFund] = useState<Awaited<ReturnType<typeof api.fundamentals>> | null>(null);
  const [div, setDiv] = useState<Awaited<ReturnType<typeof api.ngxDividends>> | null>(null);
  const [news, setNews] = useState<Awaited<ReturnType<typeof api.ngxNews>>>([]);

  useEffect(() => {
    setScore(null); setFund(null); setDiv(null); setNews([]);
    api.score(ticker, market).then(setScore).catch(() => setScore(null));
    api.fundamentals(ticker, market).then(setFund).catch(() => setFund(null));
    if (market === "NGX") {
      api.ngxDividends(ticker).then(setDiv).catch(() => setDiv(null));
      api.ngxNews(ticker).then(setNews).catch(() => setNews([]));
    }
  }, [ticker, market]);

  return (
    <div className="space-y-3">
      <Title>Deep Dive · fundamentals, score proof and income</Title>
      <input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())}
        className="w-40 rounded border border-hairline bg-surface px-3 py-2 text-sm outline-none focus:border-slate" />
      {fund && (
        <>
          <div className="text-base font-bold">{fund.name}
            <span className="ml-2 text-xs font-normal text-slate">{ticker} · {fund.sector} · {fund.industry}</span>
          </div>
          {fund.description && <div className="max-w-4xl text-xs leading-relaxed text-slate">{fund.description}</div>}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Field label="Market cap" value={money(fund.market_cap, market, 0)} />
            <Field label="P/E" value={fund.pe_ratio ? Number(fund.pe_ratio).toFixed(2) : "—"} />
            <Field label="Dividend / share" value={money(fund.annual_dividend, market)} />
            <Field label="Yield" value={fund.dividend_yield_pct ? `${fund.dividend_yield_pct.toFixed(2)}%` : "none"} />
            <Field label="Frequency" value={fund.frequency ?? "—"} />
            <Field label="Payout ratio" value={fund.payout_pct ? `${fund.payout_pct.toFixed(1)}%` : "—"} />
            <Field label="Last ex-date" value={fund.last_ex ?? "—"} />
            <Field label="Last pay date" value={fund.last_pay ?? "—"} />
          </div>
        </>
      )}
      {score && (
        <div className="panel space-y-2 p-3">
          <div className="text-xs font-semibold">
            God Score <span className="num">{score.score.toFixed(1)}/100</span>
            <span className={score.label === "BUY" ? "ml-2 text-up" : score.label === "SELL" ? "ml-2 text-down" : "ml-2 text-[#F5C542]"}>{score.label}</span>
          </div>
          <div className="text-xs text-slate">{score.explanation}</div>
          <table className="w-full text-xs">
            <thead className="text-left text-slate"><tr><th className="py-1">Factor</th><th>Reading</th><th className="num">Score</th><th className="num">Weight</th><th className="num">Contribution</th></tr></thead>
            <tbody>
              {score.factors.map((f) => (
                <tr key={f.Factor} className="border-t border-hairline">
                  <td className="py-1 font-semibold">{f.Factor}</td>
                  <td className="text-slate">{f.Reading}</td>
                  <td className={`num ${f.Score >= 0 ? "text-up" : "text-down"}`}>{f.Score.toFixed(2)}</td>
                  <td className="num text-slate">{f.Weight.toFixed(2)}</td>
                  <td className={`num ${f.Contribution >= 0 ? "text-up" : "text-down"}`}>{f.Contribution.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {score?.proof && score.proof.length > 0 && (
        <div className="panel p-3">
          <div className="mb-1 text-[11px] uppercase tracking-wider text-slate">Proof · forward return after each signal</div>
          <table className="w-full text-xs">
            <thead className="text-left text-slate"><tr><th>Horizon</th><th>Signal</th><th className="num">Samples</th><th className="num">Win rate</th><th className="num">Avg return</th></tr></thead>
            <tbody>
              {score.proof.map((row, i) => (
                <tr key={i} className="border-t border-hairline">
                  <td className="py-1">{row.Horizon}</td><td>{row.Signal}</td>
                  <td className="num text-right">{row.Samples}</td>
                  <td className="num text-right">{row["Win Rate"].toFixed(1)}%</td>
                  <td className={`num text-right ${row["Avg Return"] >= 0 ? "text-up" : "text-down"}`}>{pct(row["Avg Return"])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {market === "NGX" && div && div.history.length > 0 && (
        <div className="panel p-3">
          <div className="mb-1 text-[11px] uppercase tracking-wider text-slate">Dividend payments</div>
          <table className="w-full text-xs">
            <tbody>
              {div.history.map((row, i) => (
                <tr key={i} className="border-t border-hairline">
                  <td className="py-1">{String(row["Ex-Date"])}</td>
                  <td className="num text-right">₦{Number(row.Amount).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {news.length > 0 && (
        <div className="panel p-3 text-xs">
          <div className="mb-1 text-[11px] uppercase tracking-wider text-slate">News</div>
          <ul className="space-y-1">
            {news.slice(0, 6).map((n, i) => (
              <li key={i} className="border-t border-hairline pt-1">
                <a href={n.link} target="_blank" rel="noreferrer" className="hover:underline">{n.title}</a>
                <span className="ml-2 text-slate">{n.publisher} · {n.when}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- AI Advisor
export function AiAdvisorView({ market }: { market: Market }) {
  const [ticker, setTicker] = useState(market === "NGX" ? "DANGCEM" : "NVDA");
  const [persona, setPersona] = useState("Balanced");
  const [result, setResult] = useState<Awaited<ReturnType<typeof api.advisor>> | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function ask() {
    setBusy(true); setError(""); setResult(null);
    try {
      setResult(await api.advisor(ticker, market, persona));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Advisor failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <Title>AI Advisor · grounded in your real score and holdings</Title>
      <div className="panel flex flex-wrap gap-2 p-3">
        <input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())}
          className="w-32 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <select value={persona} onChange={(e) => setPersona(e.target.value)}
          className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          {["Balanced", "Momentum Rider", "Mean Reversion", "Conservative"].map((p) => <option key={p}>{p}</option>)}
        </select>
        <button onClick={ask} disabled={busy}
          className="min-h-[44px] rounded border border-hairline px-4 text-sm hover:border-slate disabled:opacity-50">
          {busy ? "Thinking…" : "Ask the AI"}
        </button>
      </div>
      {error && <div className="text-xs text-down">{error}</div>}
      {result && (
        <div className="panel space-y-2 p-4">
          <div className="text-xs text-slate">
            {result.symbol} · God Score <span className="num font-semibold text-[#E6EAF2]">{result.score.toFixed(1)}</span> ({result.label}) ·
            provider: {result.provider}
          </div>
          <div className="whitespace-pre-wrap text-sm leading-relaxed">{result.answer}</div>
          <div className="text-[11px] text-slate">
            Context sent: price {money(result.context.price, market)} · holdings {result.context.holdings.length} · factors {result.factors.length}
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------- Data Explorer
export function DataExplorerView({ market }: { market: Market }) {
  const [ticker, setTicker] = useState(market === "NGX" ? "DANGCEM" : "SPY");
  const [period, setPeriod] = useState("1y");
  const [interval, setInterval] = useState("1d");
  const [bars, setBars] = useState<Awaited<ReturnType<typeof api.history>>>([]);

  useEffect(() => {
    api.history(ticker, market, period, interval).then(setBars).catch(() => setBars([]));
  }, [ticker, market, period, interval]);

  function download(kind: "csv" | "json") {
    const content = kind === "csv"
      ? ["Date,Open,High,Low,Close,Volume", ...bars.map((b) => [b.Date, b.Open, b.High, b.Low, b.Close, b.Volume].join(","))].join("\n")
      : JSON.stringify(bars, null, 2);
    const url = URL.createObjectURL(new Blob([content], { type: kind === "csv" ? "text/csv" : "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `stock_god_${ticker}_${period}.${kind}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-3">
      <Title>Data Explorer · inspect the real tape</Title>
      <div className="panel flex flex-wrap gap-2 p-3">
        <input value={ticker} onChange={(e) => setTicker(e.target.value.toUpperCase())}
          className="w-28 rounded border border-hairline bg-canvas px-2 py-2 text-sm" />
        <select value={period} onChange={(e) => setPeriod(e.target.value)} className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          {["1mo", "3mo", "6mo", "1y", "2y", "5y", "max"].map((p) => <option key={p}>{p}</option>)}
        </select>
        <select value={interval} onChange={(e) => setInterval(e.target.value)} className="rounded border border-hairline bg-canvas px-2 py-2 text-sm">
          {(market === "NGX" ? ["1d", "1wk", "1mo"] : ["1d", "1wk", "1mo", "1h", "30m", "15m"]).map((i) => <option key={i}>{i}</option>)}
        </select>
        <button onClick={() => download("csv")} className="min-h-[44px] rounded border border-hairline px-3 text-xs hover:border-slate">CSV</button>
        <button onClick={() => download("json")} className="min-h-[44px] rounded border border-hairline px-3 text-xs hover:border-slate">JSON</button>
      </div>
      <div className="text-xs text-slate">{bars.length} real bars · first {bars[0]?.Date ?? "—"} · last {bars[bars.length - 1]?.Date ?? "—"}</div>
      <div className="panel max-h-[420px] overflow-auto">
        <table className="w-full text-xs">
          <thead className="sticky top-0 bg-surface text-left text-slate">
            <tr><th className="px-3 py-2">Date</th><th className="num">Open</th><th className="num">High</th><th className="num">Low</th><th className="num">Close</th><th className="num">Volume</th></tr>
          </thead>
          <tbody>
            {[...bars].reverse().map((b, i) => (
              <tr key={i} className="border-t border-hairline">
                <td className="px-3 py-1">{b.Date.slice(0, 10)}</td>
                <td className="num text-right">{b.Open.toFixed(2)}</td>
                <td className="num text-right">{b.High.toFixed(2)}</td>
                <td className="num text-right">{b.Low.toFixed(2)}</td>
                <td className="num text-right">{b.Close.toFixed(2)}</td>
                <td className="num pr-3 text-right">{b.Volume?.toLocaleString() ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- Travel Fund
export function TravelFundView() {
  const [cost, setCost] = useState(850000);
  const [months, setMonths] = useState(12);
  const [rate, setRate] = useState(15);
  const [usdNgn, setUsdNgn] = useState<number | null>(null);
  const [inflation, setInflation] = useState<number | null>(null);

  useEffect(() => {
    api.fx().then((f) => setUsdNgn(f.usd_ngn)).catch(() => setUsdNgn(null));
    api.inflation("NG").then((d) => setInflation(d.series[d.series.length - 1]?.inflation ?? null)).catch(() => setInflation(null));
  }, []);

  const r = rate / 100;
  const rm = Math.pow(1 + r, 1 / 12) - 1;
  const lump = cost / Math.pow(1 + r, months / 12);
  const monthly = rm === 0 ? cost / months : (cost * rm) / (Math.pow(1 + rm, months) - 1);
  const realCost = inflation === null ? null : cost * Math.pow(1 + inflation / 100, months / 12);

  return (
    <div className="space-y-3">
      <Title>Travel Fund · real FX and inflation aware</Title>
      <div className="panel flex flex-wrap gap-2 p-3 text-sm">
        <label className="text-xs text-slate">Flight cost (₦)
          <input type="number" value={cost} onChange={(e) => setCost(Number(e.target.value))}
            className="ml-1 w-32 rounded border border-hairline bg-canvas px-2 py-1.5 text-sm text-[#E6EAF2]" />
        </label>
        <label className="text-xs text-slate">Months
          <input type="number" value={months} onChange={(e) => setMonths(Math.max(1, Number(e.target.value)))}
            className="ml-1 w-20 rounded border border-hairline bg-canvas px-2 py-1.5 text-sm text-[#E6EAF2]" />
        </label>
        <label className="text-xs text-slate">Assumed return %
          <input type="number" value={rate} onChange={(e) => setRate(Number(e.target.value))}
            className="ml-1 w-20 rounded border border-hairline bg-canvas px-2 py-1.5 text-sm text-[#E6EAF2]" />
        </label>
      </div>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        <Field label="Invest today (one-off)" value={money(lump, "NGX", 0)} />
        <Field label="Or save monthly" value={money(monthly, "NGX", 0)} />
        <Field label="Inflation-adjusted cost" value={realCost ? money(realCost, "NGX", 0) : "inflation unavailable"} />
      </div>
      <div className="panel p-3 text-xs text-slate">
        <div className="num text-sm text-[#E6EAF2]">1 USD = {usdNgn ? `₦${usdNgn.toFixed(2)}` : "—"}</div>
        <div>That flight ({money(cost, "NGX", 0)}) is ≈ {usdNgn ? `$${(cost / usdNgn).toLocaleString("en-US", { maximumFractionDigits: 0 })}` : "—"} at the live Yahoo rate.</div>
        <div>Latest Nigeria CPI inflation: {inflation === null ? "unavailable" : `${inflation.toFixed(1)}%`} (World Bank). The cost figure shows what the same trip needs if fares rise with inflation until you travel.</div>
      </div>
    </div>
  );
}
