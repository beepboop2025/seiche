import UsdFundingSummary from "../UsdFundingSummary";
import { useEffect, useMemo, useRef, useState } from "react";
import { API_BASE } from "../apiBase";
import { authHeaders } from "../auth";
import Chart from "../Chart";
import IndiaFunding, { type IndiaDesk } from "./IndiaFunding";
import CountryFunding, { type CountryFundingCollection } from "./CountryFunding";
import { P } from "../palette";
import { moneyMarketSharePath } from "../shareRoutes";
import { MAX_WATCHED_MARKETS, filterWatchedMarkets, missingWatchedMarkets } from "../moneyMarketWatchlist";
import { useMoneyMarketWatchlist } from "../useMoneyMarketWatchlist";
import { moneyMarketDisplay } from "../snapshotStatus";
import {
  ECB_USD_CNY_QUERY,
  currencyDirection,
  readEcbUsdReferences,
  signedPercent,
  transmissionInputs,
  type EcbUsdReferences,
} from "../ecbReference";
import { usdAtlasDesk, usdChartPanes } from "../usdAtlasDesk";
import "../styles-money-markets.css";

type UnknownRecord = Record<string, unknown>;
type DeskView = "usd" | "briefing" | "world" | "lab" | "china" | "india" | "countries" | "notes";

interface MoneyMarketMetric {
  id: string;
  mnemonic?: string | null;
  label: string;
  semantic_role?: string | null;
  availability?: string | null;
  value?: number | null;
  unit?: string | null;
  asof?: string | null;
  published_at?: string | null;
  cadence?: string | null;
  expected_next_update?: string | null;
  source?: string | null;
  source_url?: string | null;
  source_tier?: string | null;
  redistribution_status?: string | null;
  revision_status?: string | null;
  confidence?: string | null;
  status?: string | null;
  change_1_observation?: number | null;
  change_5_observations?: number | null;
  change_20_observations?: number | null;
  change_unit?: string | null;
  change_1d?: number | null;
  change_5d?: number | null;
  change_20d?: number | null;
  change_1w?: number | null;
  change_4w?: number | null;
  change_13w?: number | null;
  change_1m?: number | null;
  change_3m?: number | null;
  change_12m?: number | null;
  robust_z_1y?: number | null;
  robust_z_window?: string | null;
  change_vol_20_annualized?: number | null;
  change_vol_unit?: string | null;
  robust_z?: number | null;
  own_history_z?: number | null;
  percentile_3y?: number | null;
  percentile_window?: string | null;
  percentile?: number | null;
  own_history_percentile?: number | null;
  n_observations?: number | null;
  day_count?: string | null;
  compounding?: string | null;
  formula?: string | null;
  formula_version?: string | null;
  alignment?: string | null;
  explanation?: string | null;
  unavailable_reason?: string | null;
  freshness?: string | null;
  age_days_vs_evaluation_asof?: number | null;
  history?: unknown;
}

interface MarketCoverage {
  declared_instruments?: number;
  public_available?: number;
  derived_context?: number;
  restricted?: number;
  unavailable?: number;
  coverage_pct?: number | null;
}

interface MarketAdapter {
  adapter_id?: string;
  classification?: string;
  redistribution_status?: string;
  expected_cadence?: string;
  source_url?: string | null;
  last_run_status?: string | null;
  last_finished_at?: string | null;
  next_due?: string | null;
  fault?: unknown;
}

interface MoneyMarket {
  funding_curve?: IndiaDesk;
  market_id: string;
  monetary_area_id?: string;
  region: string;
  display_name: string;
  jurisdiction_codes?: string[];
  currency: string;
  timezone?: string;
  settlement_calendar?: string;
  policy_regime?: string;
  support_status?: string;
  status?: string;
  plain_language?: string;
  quant_read?: string;
  countercase?: unknown;
  benchmark?: MoneyMarketMetric | null;
  derived_benchmark?: MoneyMarketMetric | null;
  policy_anchor?: MoneyMarketMetric | null;
  policy_relative_spread?: MoneyMarketMetric | null;
  metrics: MoneyMarketMetric[];
  coverage: MarketCoverage;
  adapters?: MarketAdapter[];
  faults?: MarketAdapter[];
  events?: Array<{ event_id?: string; label?: string }>;
  known_gaps?: string[];
}

interface ExpansionRow {
  market_id?: string;
  region?: string;
  currency?: string;
  market?: string;
  benchmark?: string;
  benchmark_kind?: string;
  authority?: string;
  source_url?: string;
  access?: string;
  access_note?: string;
  confidence?: string;
  status?: string;
  verified_on?: string;
}

interface MoneyMarketAtlas {
  country_funding?: CountryFundingCollection;
  ok?: boolean;
  schema?: string;
  generated_at?: string;
  status?: string;
  plain_language?: string;
  quant_read?: string;
  strongest_divergence?: unknown;
  countercase?: unknown;
  coverage?: {
    declared_markets?: number;
    live_benchmarks?: number;
    available_benchmarks?: number;
    stale_benchmarks?: number;
    derived_context_benchmarks?: number;
    policy_only_markets?: number;
    planned_markets?: number;
    expansion_markets?: number;
    global_discovery_universe?: number;
    expansion_regions?: number;
    source_verified_candidates?: number;
    access_review_candidates?: number;
    methodology_review_candidates?: number;
    research_queue_candidates?: number;
    compliance_blocked_candidates?: number;
  };
  markets: MoneyMarket[];
  expansion_ledger?: ExpansionRow[];
  expansion_scope?: Record<string, unknown>;
  methodology?: Record<string, unknown>;
  caveats?: string[];
  legal_notices?: unknown;
}

interface UsdSection {
  id: string;
  label: string;
  plain_language?: string;
  status?: string;
  available_metrics?: number;
  total_metrics?: number;
  metrics: MoneyMarketMetric[];
}

interface UsdSource {
  id?: string;
  label?: string;
  publisher?: string;
  series?: string;
  cadence?: string;
  available?: boolean;
  observations?: number;
  coverage_start?: string | null;
  asof?: string | null;
  age_days_vs_desk_asof?: number | null;
  age_days_vs_evaluation_asof?: number | null;
  freshness?: string;
  source_url?: string | null;
}

interface UsdChart {
  id?: string;
  label?: string;
  cadence?: string;
  columns?: string[];
  rows?: unknown;
  sampling?: string;
  no_forward_fill?: boolean;
}

interface UsdMoneyMarketEngine {
  ok?: boolean;
  schema?: string;
  asof?: string;
  context_only?: boolean;
  regime?: {
    state?: string;
    worst_stress_percentile?: number | null;
    raw_worst_stress_percentile?: number | null;
    bonferroni_adjusted_worst_stress_percentile?: number | null;
    worst_indicator?: unknown;
    familywise_adjustment?: {
      method?: string;
      eligible_hypotheses?: number;
      headline_uses?: string;
    };
    minimum_history?: string;
    rule?: string;
    status?: string;
  };
  plain_language?: string;
  quant_read?: string;
  strongest_signal?: unknown;
  countercase?: unknown;
  coverage?: {
    available_metrics?: number;
    total_metrics?: number;
    coverage_pct?: number | null;
    available_sources?: number;
    total_sources?: number;
  };
  freshness?: {
    desk_asof?: string;
    evaluation_asof?: string;
    basis?: string;
    status_counts?: Record<string, number>;
  };
  sections: UsdSection[];
  charts?: Record<string, UsdChart>;
  methodology?: Record<string, unknown>;
  formulas?: Array<{ id?: string; expression?: string; alignment?: string; unit?: string }>;
  caveats?: string[];
  source_metadata?: UsdSource[];
  sources?: UsdSource[];
  legal_notices?: unknown;
}

interface LegalNotice {
  title: string;
  text: string;
  url: string | null;
}

interface Props {
  snap: {
    generated_at?: string;
    engines?: {
      money_market?: unknown;
      harbors?: unknown;
    };
  };
  /** The publisher withheld the funding board under its source-rights policy. */
  boardWithheld?: boolean;
}

/** Whether the funding board, which carries the overview engines, reached this view. */
type BoardState = "loaded" | "withheld" | "not_loaded";

type EcbReferenceState =
  | { status: "idle" | "loading" }
  | { status: "ready"; data: EcbUsdReferences }
  | { status: "error"; message: string };

interface HarborReading {
  harbor?: string;
  cadence?: string;
  stress?: number | null;
  stress_coverage?: number | null;
  regime?: string | null;
  rate?: {
    label?: string;
    last_pct?: number | null;
    asof?: string | null;
    chg_6m_bp?: number | null;
    chg_1y_bp?: number | null;
    n_obs?: number | null;
  } | null;
  rate2?: {
    label?: string;
    last_pct?: number | null;
    asof?: string | null;
  } | null;
  fx?: {
    label?: string;
    last?: number | null;
    asof?: string | null;
    chg_60d_pct?: number | null;
    vol10_ann_pct?: number | null;
  } | null;
  note?: string | null;
}

interface HarborsEngine {
  ok?: boolean;
  reason?: string;
  /** "source_rights_restricted" when a publisher served the restriction in place of the engine. */
  category?: string;
  asof?: string;
  harbors?: HarborReading[];
  rate_rows?: unknown;
  rate_labels?: string[];
  fx_rows?: unknown;
  fx_labels?: string[];
  caveats?: string[];
  method?: string;
}

const isRecord = (value: unknown): value is UnknownRecord =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const finite = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) ? value : null;

const safeString = (value: unknown): string =>
  typeof value === "string" ? value : "";

function parseAtlas(value: unknown): MoneyMarketAtlas | null {
  if (!isRecord(value) || !Array.isArray(value.markets)) return null;
  const markets = value.markets.filter((item): item is MoneyMarket => {
    if (!isRecord(item)) return false;
    return typeof item.market_id === "string"
      && typeof item.display_name === "string"
      && typeof item.currency === "string"
      && typeof item.region === "string"
      && Array.isArray(item.metrics);
  });
  if (markets.length === 0) return null;
  return { ...(value as unknown as MoneyMarketAtlas), markets };
}

function parseUsdEngine(value: unknown): UsdMoneyMarketEngine | null {
  if (!isRecord(value) || !Array.isArray(value.sections)) return null;
  const sections = value.sections.filter((item): item is UsdSection =>
    isRecord(item)
    && typeof item.id === "string"
    && typeof item.label === "string"
    && Array.isArray(item.metrics));
  if (sections.length === 0) return null;
  return { ...(value as unknown as UsdMoneyMarketEngine), sections };
}

function prose(value: unknown): string {
  if (typeof value === "string") return value;
  if (!isRecord(value)) return "";
  const fields = ["reading", "explanation", "interpretation", "limit", "why_selected", "use"];
  return fields.map((key) => safeString(value[key])).filter(Boolean).join(" ");
}

function urlOrNull(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}

function readLegalNotices(value: unknown): LegalNotice[] {
  const notices: LegalNotice[] = [];
  const visit = (item: unknown, fallbackTitle = "Source terms") => {
    if (typeof item === "string" && item.trim()) {
      notices.push({ title: fallbackTitle, text: item.trim(), url: null });
      return;
    }
    if (Array.isArray(item)) {
      item.forEach((child) => visit(child, fallbackTitle));
      return;
    }
    if (!isRecord(item)) return;
    if (Array.isArray(item.notices)) visit(item.notices, fallbackTitle);
    const title = safeString(item.title)
      || safeString(item.label)
      || safeString(item.source)
      || fallbackTitle;
    const text = safeString(item.text)
      || safeString(item.notice)
      || safeString(item.statement)
      || safeString(item.body);
    const url = urlOrNull(item.url)
      || urlOrNull(item.terms_url)
      || urlOrNull(item.terms);
    if (text) {
      notices.push({ title, text, url });
      return;
    }
    for (const [key, child] of Object.entries(item)) {
      if (key !== "notices" && key !== "url" && key !== "terms_url" && key !== "terms") {
        visit(child, key.replaceAll("_", " "));
      }
    }
  };
  visit(value);
  return notices;
}

const NY_FED_FALLBACK_NOTICE: LegalNotice = {
  title: "NY Fed terms / independence",
  text: "Federal Reserve Bank of New York data are used under its published Terms of Use. Seiche is independent and is not affiliated with, sponsored by, or endorsed by the Federal Reserve Bank of New York or the Federal Reserve System.",
  url: "https://www.newyorkfed.org/privacy/termsofuse",
};

const GENERAL_INDEPENDENCE_NOTICE: LegalNotice = {
  title: "Source attribution is not endorsement",
  text: "Authority names identify the origin of public evidence. Seiche is independent; no listed central bank, treasury, statistical office or benchmark administrator sponsors or endorses this product or Seiche’s derived analysis.",
  url: null,
};

function isPublicValue(metric: MoneyMarketMetric | null | undefined): boolean {
  if (!metric) return false;
  const availability = (metric.availability || "AVAILABLE").toUpperCase();
  const redistribution = (metric.redistribution_status || "allowed").toLowerCase();
  return availability === "AVAILABLE"
    && redistribution !== "prohibited"
    && redistribution !== "derived_only"
    && finite(metric.value) !== null;
}

function isDerivedContext(metric: MoneyMarketMetric | null | undefined): boolean {
  if (!metric) return false;
  return (metric.availability || "").toUpperCase() === "DERIVED_CONTEXT";
}

function hasCurrentClock(metric: MoneyMarketMetric | null | undefined): boolean {
  if (!metric || !isPublicValue(metric)) return false;
  const clock = (metric.freshness || metric.status || "").toLowerCase();
  return clock === "fresh" || clock === "aging" || clock === "available" || clock === "live";
}

function mayShowStatistics(metric: MoneyMarketMetric | null | undefined): boolean {
  if (!metric) return false;
  const availability = (metric.availability || "AVAILABLE").toUpperCase();
  const redistribution = (metric.redistribution_status || "allowed").toLowerCase();
  return (availability === "AVAILABLE" || availability === "DERIVED_CONTEXT")
    && redistribution !== "prohibited";
}

function hasCurrentStatistics(metric: MoneyMarketMetric | null | undefined): boolean {
  if (!mayShowStatistics(metric)) return false;
  const clock = (metric?.freshness || metric?.status || "").toLowerCase();
  return clock === "fresh" || clock === "aging" || clock === "available" || clock === "live";
}

function comparisonBenchmark(market: MoneyMarket): MoneyMarketMetric | null {
  return market.benchmark || market.derived_benchmark || null;
}

function ownPercentile(metric: MoneyMarketMetric | null | undefined): number | null {
  if (!metric) return null;
  return finite(metric.own_history_percentile)
    ?? finite(metric.percentile)
    ?? finite(metric.percentile_3y);
}

function ownZ(metric: MoneyMarketMetric | null | undefined): number | null {
  if (!metric) return null;
  return finite(metric.own_history_z)
    ?? finite(metric.robust_z)
    ?? finite(metric.robust_z_1y);
}

// The span a statistic really rests on: "3-year", or "6-week" for a market
// whose history has not yet filled the nominal window.
function windowNote(label: string | null | undefined): string {
  const text = (label || "").trim();
  return text && text !== "insufficient history" ? " · " + text + " window" : "";
}

function clamp(value: number, low: number, high: number): number {
  return Math.max(low, Math.min(high, value));
}

function fmt(value: number | null | undefined, unit?: string | null, signed = false): string {
  const number = finite(value);
  if (number === null) return "Unavailable";
  const abs = Math.abs(number);
  const digits = abs >= 1000 ? 0 : abs >= 100 ? 1 : abs >= 10 ? 2 : 3;
  const prefix = signed && number > 0 ? "+" : "";
  const suffix = unit ? " " + unit : "";
  return prefix + number.toLocaleString(undefined, { maximumFractionDigits: digits }) + suffix;
}

function formatCadence(value: string | null | undefined): string {
  const cadence = (value || "").trim();
  const known: Record<string, string> = {
    P1D: "daily",
    P1W: "weekly",
    P1M: "monthly",
    P3M: "quarterly",
  };
  return known[cadence.toUpperCase()] || cadence || "clock unavailable";
}

function shortDate(value: string | null | undefined): string {
  if (!value) return "not published";
  return value.slice(0, 16).replace("T", " ");
}

function statusTone(value: string | null | undefined): string {
  const status = (value || "").toLowerCase();
  if (status.includes("derived")) return "restricted";
  if (status.includes("verified") || status.includes("fresh") || status.includes("success") || status.includes("live") || status === "normal") return "fresh";
  if (status.includes("review") || status.includes("research") || status.includes("aging") || status.includes("watch") || status.includes("partial")) return "aging";
  if (status.includes("stale") || status.includes("strain")) return "stale";
  if (status.includes("stress") || status.includes("fault") || status.includes("dead") || status.includes("fail")) return "dead";
  if (status.includes("block") || status.includes("compliance") || status.includes("restrict") || status.includes("withheld")) return "restricted";
  return "neutral";
}

function statusLabel(metric: MoneyMarketMetric | null | undefined): string {
  if (!metric) return "unavailable";
  if ((metric.availability || "").toUpperCase() === "DERIVED_CONTEXT") {
    const clock = (metric.freshness || metric.status || "").toLowerCase();
    if (clock.includes("stale") || clock.includes("dead")) return "stale · derived context";
    if (clock.includes("aging")) return "aging · derived context";
    return "derived context";
  }
  if ((metric.availability || "").toUpperCase() === "RESTRICTED") return "restricted";
  if ((metric.availability || "").toUpperCase() === "UNAVAILABLE") return "unavailable";
  if (metric.freshness) return metric.freshness.replaceAll("_", " ").toLowerCase();
  return (metric.status || metric.availability || "available").replaceAll("_", " ").toLowerCase();
}

function pressureLabel(percentile: number | null): string {
  if (percentile === null) return "history building";
  if (percentile >= 90) return "upper historical tail";
  if (percentile >= 75) return "above its usual range";
  if (percentile <= 10) return "lower historical tail";
  if (percentile <= 25) return "below its usual range";
  return "inside its usual range";
}

function coverageWidth(value: number | null | undefined): string {
  const number = finite(value);
  return String(clamp(number ?? 0, 0, 100)) + "%";
}

function historyRows(metric: MoneyMarketMetric | null | undefined): (string | number | null)[][] {
  if (!metric || !Array.isArray(metric.history) || !isPublicValue(metric)) return [];
  const rows: Array<[string, number]> = [];
  for (const item of metric.history) {
    if (!Array.isArray(item) || typeof item[0] !== "string") continue;
    const value = finite(item[1]);
    if (value === null || Number.isNaN(Date.parse(item[0]))) continue;
    rows.push([item[0], value]);
  }
  return rows.sort((left, right) => left[0].localeCompare(right[0]));
}

function publicAdapters(adapters: MarketAdapter[] | undefined): MarketAdapter[] {
  return (adapters || []).filter((adapter) => {
    const redistribution = (adapter.redistribution_status || "").toLowerCase();
    const classification = (adapter.classification || "").toLowerCase();
    return redistribution !== "prohibited" && classification !== "tenant_market_data";
  });
}

function nativeChange(metric: MoneyMarketMetric): { label: string; value: number | null } {
  const candidates: Array<[string, unknown]> = [
    ["1 obs", metric.change_1_observation],
    ["1d", metric.change_1d],
    ["1w", metric.change_1w],
    ["1m", metric.change_1m],
    ["5 obs", metric.change_5_observations],
    ["5d", metric.change_5d],
    ["4w", metric.change_4w],
    ["3m", metric.change_3m],
  ];
  for (const [label, value] of candidates) {
    const number = finite(value);
    if (number !== null) return { label, value: number };
  }
  return { label: "native", value: null };
}

function fallbackAtlas(engine: UsdMoneyMarketEngine, generatedAt?: string): MoneyMarketAtlas {
  const metrics = engine.sections.flatMap((section) =>
    section.metrics.map((metric) => ({
      ...metric,
      availability: (metric.status || "").toLowerCase() === "available" ? "AVAILABLE" : "UNAVAILABLE",
      redistribution_status: "allowed",
      history: [],
    })));
  const byId = new Map(metrics.map((metric) => [metric.id, metric]));
  const available = metrics.filter(isPublicValue).length;
  const total = metrics.length;
  const benchmark = byId.get("policy.sofr") || null;
  const anchor = byId.get("policy.iorb") || null;
  const spread = byId.get("policy.sofr_minus_iorb") || null;
  const benchmarkIsCurrent = hasCurrentClock(benchmark);
  return {
    ok: true,
    schema: "seiche.money-market.usd-fallback.v1",
    generated_at: engine.asof || generatedAt,
    status: "USD_FALLBACK",
    plain_language: engine.plain_language,
    quant_read: engine.quant_read,
    strongest_divergence: engine.strongest_signal,
    countercase: engine.countercase,
    coverage: { declared_markets: 1, live_benchmarks: benchmarkIsCurrent ? 1 : 0, planned_markets: 0 },
    markets: [{
      market_id: "US-USD",
      monetary_area_id: "US",
      region: "Americas",
      display_name: "United States dollar",
      jurisdiction_codes: ["US"],
      currency: "USD",
      timezone: "America/New_York",
      settlement_calendar: "US federal business days",
      policy_regime: "floor system",
      support_status: "supported",
      status: benchmarkIsCurrent
        ? "LIVE_REFERENCE"
        : isPublicValue(benchmark)
          ? "STALE_REFERENCE"
          : "DECLARED_UNAVAILABLE",
      plain_language: engine.plain_language,
      quant_read: engine.quant_read,
      countercase: engine.countercase,
      benchmark,
      derived_benchmark: null,
      policy_anchor: anchor,
      policy_relative_spread: spread,
      metrics,
      coverage: {
        declared_instruments: total,
        public_available: available,
        restricted: 0,
        unavailable: total - available,
        coverage_pct: total ? 100 * available / total : 0,
      },
      adapters: [],
      faults: [],
      known_gaps: metrics.filter((metric) => !isPublicValue(metric)).map((metric) => metric.label),
    }],
    expansion_ledger: [],
    methodology: engine.methodology,
    caveats: [
      "The global v2 atlas is unavailable. This view is limited to the USD desk carried in the overview snapshot.",
      ...(engine.caveats || []),
    ],
  };
}

function StatusPill({ value }: { value: string | null | undefined }) {
  return <span className={"mm-state mm-state--" + statusTone(value)}>{(value || "unknown").replaceAll("_", " ")}</span>;
}

function SectionHead({ eyebrow, title, note, titleId }: { eyebrow: string; title: string; note?: string; titleId?: string }) {
  return (
    <header className="mm-section-head">
      <div>
        <h2 id={titleId}>{title}</h2>
        <p className="x-under">{eyebrow}</p>
      </div>
      {note && <p>{note}</p>}
    </header>
  );
}

function LegalNoticePanel({ notices, title = "Source terms and independence" }: { notices: LegalNotice[]; title?: string }) {
  return (
    <div className="mm-legal" aria-label={title}>
      <h3>{title}</h3>
      <div className="mm-legal__items">
        {notices.map((notice, index) => (
          <article key={notice.title + String(index)}>
            <b>{notice.title}</b>
            <p>{notice.text}</p>
            {notice.url && <small>Reference terms retained in Seiche’s evidence registry.</small>}
          </article>
        ))}
      </div>
    </div>
  );
}

function ClearingLadder({ market }: { market: MoneyMarket }) {
  const benchmark = market.benchmark;
  const contextBenchmark = comparisonBenchmark(market);
  const derivedOnly = !benchmark && isDerivedContext(contextBenchmark);
  const anchor = market.policy_anchor;
  const spread = market.policy_relative_spread;
  const percentile = mayShowStatistics(contextBenchmark) ? ownPercentile(contextBenchmark) : null;
  const z = mayShowStatistics(contextBenchmark) ? ownZ(contextBenchmark) : null;
  const markerBottom = percentile === null ? 50 : clamp(percentile, 2, 98);
  const rungs = [90, 75, 50, 25, 10];
  return (
    <figure className="mm-ladder" aria-labelledby="mm-ladder-caption">
      <figcaption id="mm-ladder-caption">
        <span>Clearing ladder, own history</span>
        <strong>{contextBenchmark?.label || "Local benchmark unavailable"}</strong>
        <small>
          Vertical position is this benchmark’s own-history percentile, never a cross-currency rate scale.
          {derivedOnly ? " The raw licensed quote and history are withheld." : ""}
        </small>
      </figcaption>
      <div className="mm-ladder__body">
        <div className="mm-ladder__rail" aria-hidden="true">
          {rungs.map((rung) => (
            <div className="mm-ladder__rung" key={rung} style={{ bottom: String(rung) + "%" }}>
              <i />
              <span>p{rung}</span>
            </div>
          ))}
          {percentile !== null && (
            <div className="mm-ladder__marker" style={{ bottom: String(markerBottom) + "%" }}>
              <b>{market.currency}</b>
              <span>p{percentile.toFixed(1)}</span>
            </div>
          )}
          {percentile === null && <div className="mm-ladder__ghost">history<br />building</div>}
        </div>
        <div className="mm-ladder__readout">
          <div>
            <span>Local print</span>
            <strong>{isPublicValue(benchmark) ? fmt(benchmark?.value, benchmark?.unit) : derivedOnly ? "Withheld" : "unavailable"}</strong>
            <small>{shortDate(contextBenchmark?.asof)} · {formatCadence(contextBenchmark?.cadence)}</small>
          </div>
          <div>
            <span>Policy anchor</span>
            <strong>{isPublicValue(anchor) ? fmt(anchor?.value, anchor?.unit) : "unavailable"}</strong>
            <small>{anchor?.label || "compatible anchor not available"}</small>
          </div>
          <div>
            <span>Same-date gap</span>
            <strong>{isPublicValue(spread) ? fmt(spread?.value, spread?.unit, true) : "unavailable"}</strong>
            <small>{spread?.alignment || "no compatible same-date intersection"}</small>
          </div>
        </div>
      </div>
      <dl className="mm-ladder__stats">
        <div><dt>own-history position</dt><dd>{percentile === null ? "insufficient history" : "p" + percentile.toFixed(1) + " · " + pressureLabel(percentile) + windowNote(contextBenchmark?.percentile_window)}</dd></div>
        <div><dt>robust deviation</dt><dd>{z === null ? "insufficient history" : fmt(z, "z", true) + windowNote(contextBenchmark?.robust_z_window)}</dd></div>
        <div><dt>sample</dt><dd>{contextBenchmark?.n_observations ?? "Unavailable"} native observations</dd></div>
      </dl>
    </figure>
  );
}

function MarketTile({ market, selected, onSelect }: { market: MoneyMarket; selected: boolean; onSelect: () => void }) {
  const benchmark = market.benchmark;
  const contextBenchmark = comparisonBenchmark(market);
  const derivedOnly = !benchmark && isDerivedContext(contextBenchmark);
  const percentile = mayShowStatistics(contextBenchmark) ? ownPercentile(contextBenchmark) : null;
  const width = percentile === null ? "0%" : String(clamp(percentile, 0, 100)) + "%";
  return (
    <button
      type="button"
      className={"mm-market-tile" + (selected ? " is-selected" : "")}
      onClick={onSelect}
      aria-pressed={selected}
    >
      <span className="mm-market-tile__top">
        <b>{market.currency}</b>
        <StatusPill value={contextBenchmark ? statusLabel(contextBenchmark) : "unavailable"} />
      </span>
      <strong>{market.display_name}</strong>
      <span className="mm-market-tile__scale" aria-hidden="true"><i style={{ width }} /></span>
      <span className="mm-market-tile__read">
        {percentile === null ? "own-history rank unavailable" : "own history p" + percentile.toFixed(1)}
      </span>
      <small>
        {isPublicValue(benchmark) ? fmt(benchmark?.value, benchmark?.unit) + " local quote" : derivedOnly ? "derived context · raw withheld" : "benchmark gap"}
        {" · "}{formatCadence(contextBenchmark?.cadence)}
      </small>
    </button>
  );
}

function MetricTable({ metrics, caption }: { metrics: MoneyMarketMetric[]; caption: string }) {
  return (
    <div className="mm-table-wrap">
      <table className="mm-table">
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th scope="col">Instrument / meaning</th>
            <th scope="col">Latest</th>
            <th scope="col">Native change</th>
            <th scope="col">Own history</th>
            <th scope="col">Clock / evidence</th>
          </tr>
        </thead>
        <tbody>
          {metrics.map((metric) => {
            const publicValue = isPublicValue(metric);
            const derivedContext = isDerivedContext(metric);
            const statisticsVisible = mayShowStatistics(metric);
            const percentile = statisticsVisible ? ownPercentile(metric) : null;
            const z = statisticsVisible ? ownZ(metric) : null;
            const change = nativeChange(metric);
            const redistribution = (metric.redistribution_status || "allowed").toLowerCase();
            const sourceVisible = redistribution !== "prohibited";
            const ageAtEvaluation = finite(metric.age_days_vs_evaluation_asof);
            return (
              <tr key={metric.id}>
                <th scope="row">
                  <b>{metric.label}</b>
                  <span>{metric.explanation || metric.semantic_role?.replaceAll("_", " ").toLowerCase() || "Official local observation."}</span>
                  {metric.formula && <small>ƒ {metric.formula}</small>}
                </th>
                <td>
                  <strong>
                    {publicValue
                      ? fmt(metric.value, metric.unit)
                      : derivedContext
                        ? "raw withheld"
                        : (metric.availability || "").toUpperCase() === "RESTRICTED"
                          ? "withheld"
                          : "Unavailable"}
                  </strong>
                  <StatusPill value={statusLabel(metric)} />
                </td>
                <td>
                  <strong>{publicValue ? fmt(change.value, metric.change_unit || metric.unit, true) : "Unavailable"}</strong>
                  <span>{change.label}</span>
                </td>
                <td>
                  <strong>{percentile === null ? "Unavailable" : "p" + percentile.toFixed(1)}</strong>
                  <span>{z === null ? "z unavailable" : fmt(z, "z", true)}</span>
                  {percentile !== null && metric.percentile_window && <small>{metric.percentile_window} window</small>}
                </td>
                <td>
                  <strong>{formatCadence(metric.cadence)}</strong>
                  <span>as of {shortDate(metric.asof)}</span>
                  {ageAtEvaluation !== null && <small>{ageAtEvaluation}d old when evaluated</small>}
                  {sourceVisible && <small>{metric.source || "source metadata unavailable"}</small>}
                  {derivedContext && <small>non-reversible statistic only · raw quote/history withheld</small>}
                  {!sourceVisible && <small>source detail withheld by the redistribution policy</small>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const CHART_COLORS = [P.calm, P.accentSoft, P.erosion, P.slate, P.stress, P.gold];

function chartRows(value: unknown): (string | number | null)[][] {
  if (!Array.isArray(value)) return [];
  const rows: (string | number | null)[][] = [];
  for (const item of value) {
    if (!Array.isArray(item) || typeof item[0] !== "string" || Number.isNaN(Date.parse(item[0]))) continue;
    rows.push([
      item[0],
      ...item.slice(1).map((cell) => cell === null ? null : finite(cell)),
    ]);
  }
  return rows.sort((left, right) => String(left[0]).localeCompare(String(right[0])));
}

function humanSeries(value: string): string {
  const known: Record<string, string> = {
    sofr_pct: "SOFR",
    effr_pct: "EFFR",
    iorb_pct: "IORB",
    bgcr_pct: "BGCR",
    tgcr_pct: "TGCR",
    dvp_pct: "DVP repo",
    tri_pct: "Tri-party repo",
    gcf_pct: "GCF repo",
    p01_pct: "SOFR p01",
    rate_pct: "SOFR",
    p99_pct: "SOFR p99",
    sofr_minus_iorb_bp: "SOFR − IORB",
    effr_minus_iorb_bp: "EFFR − IORB",
    p99_minus_rate_bp: "SOFR upper tail",
    displayed_total_b: "Comparable total",
    total_assets_b: "Total MMF assets",
    total_repo_b: "Total MMF repo",
    ficc_repo_b: "FICC repo",
    fed_repo_b: "Fed repo",
    other_repo_b: "Other repo",
  };
  return known[value] || value
    .replace(/_(pct|bp|b)$/i, "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

type ChartFamily = "rate" | "spread" | "stock" | "other";

function chartFamily(column: string): ChartFamily {
  if (column.endsWith("_pct")) return "rate";
  if (column.endsWith("_bp")) return "spread";
  if (column.endsWith("_b")) return "stock";
  return "other";
}

function chartFamilyLabel(family: ChartFamily): string {
  if (family === "rate") return "rate (%)";
  if (family === "spread") return "spread (bp)";
  if (family === "stock") return "amount ($B)";
  return "native units";
}

function splitUsdChart(chart: UsdChart): Array<{
  key: string;
  rows: (string | number | null)[][];
  series: Array<{ label: string; color: string }>;
  yLabel: string;
}> {
  const columns = Array.isArray(chart.columns) ? chart.columns.slice(1) : [];
  const sourceRows = chartRows(chart.rows);
  const families = Array.from(new Set(columns.map(chartFamily)));
  return families.flatMap((family) => {
    const indexes = columns
      .map((column, index) => ({ column, index }))
      .filter((item) => chartFamily(item.column) === family);
    if (indexes.length === 0) return [];
    const rows = sourceRows.map((row) => [row[0], ...indexes.map((item) => row[item.index + 1] ?? null)]);
    if (!rows.some((row) => row.slice(1).some((value) => finite(value) !== null))) return [];
    return [{
      key: (chart.id || chart.label || "chart") + ":" + family,
      rows,
      series: indexes.map((item, index) => ({
        label: humanSeries(item.column),
        color: CHART_COLORS[index % CHART_COLORS.length],
      })),
      yLabel: chartFamilyLabel(family),
    }];
  });
}

const USD_SECTION_CHARTS: Record<string, string[]> = {
  policy_corridor: ["policy"],
  secured_distributions: ["sofr_distribution"],
  repo_segments: ["repo_rates", "repo_volumes"],
  unsecured_funding: ["unsecured"],
  bills_cash_curve: ["bills"],
  liquidity_buffers: ["liquidity"],
  mmf_plumbing: ["mmf"],
};

function UsdChartShelf({ engine, sectionId }: { engine: UsdMoneyMarketEngine; sectionId: string }) {
  const charts = engine.charts || {};
  const panes = (USD_SECTION_CHARTS[sectionId] || [])
    .flatMap((id) => {
      const chart = charts[id];
      return chart ? splitUsdChart(chart).map((pane) => ({ ...pane, chart })) : [];
    });
  if (panes.length === 0) return null;
  return (
    <div className="mm-usd-charts" aria-label="USD section charts">
      {panes.map((pane) => (
        <article key={pane.key}>
          <header>
            <span>{pane.chart.cadence || "native cadence"}</span>
            <h3>{pane.chart.label || "USD money-market history"}</h3>
          </header>
          <Chart
            rows={pane.rows}
            series={pane.series}
            height={220}
            yLabel={pane.yLabel}
            source="Seiche point-in-time USD desk"
            note={`${pane.chart.sampling || "native observations"}; units split into separate axes`}
          />
        </article>
      ))}
    </div>
  );
}

function benchmarkPercentile(market: MoneyMarket): number | null {
  const benchmark = comparisonBenchmark(market);
  return hasCurrentStatistics(benchmark) ? ownPercentile(benchmark) : null;
}

function pressureTone(percentile: number | null): string {
  if (percentile === null) return "unknown";
  if (percentile >= 90) return "stress";
  if (percentile >= 75) return "watch";
  if (percentile <= 25) return "low";
  return "normal";
}

function PressureSonar({
  markets,
  selectedId,
  onOpen,
}: {
  markets: MoneyMarket[];
  selectedId?: string;
  onOpen: (marketId: string) => void;
}) {
  const ranked = markets
    .filter((market) => benchmarkPercentile(market) !== null)
    .sort((left, right) => (benchmarkPercentile(right) || 0) - (benchmarkPercentile(left) || 0));
  const unrankedIds = markets
    .filter((market) => benchmarkPercentile(market) === null)
    .map((market) => market.market_id);
  return (
    <figure className="mm-sonar" aria-labelledby="mm-sonar-title">
      <figcaption>
        <div><h2 id="mm-sonar-title">Pressure against evidence coverage</h2><p className="x-under">Global cash sonar</p></div>
        <p>Higher means dearer cash versus that market’s own history. Farther right means more of its declared instrument set is public.</p>
      </figcaption>
      <div className="mm-sonar__body">
        <div className="mm-sonar__plot" role="group" aria-label="Markets plotted by own-history percentile and public coverage">
          <div className="mm-sonar__bands" aria-hidden="true"><i /><i /><i /><i /></div>
          <span className="mm-sonar__axis mm-sonar__axis--y">own-history pressure ↑</span>
          <span className="mm-sonar__axis mm-sonar__axis--x">public evidence coverage →</span>
          <span className="mm-sonar__threshold mm-sonar__threshold--90" aria-hidden="true">p90</span>
          <span className="mm-sonar__threshold mm-sonar__threshold--75" aria-hidden="true">p75</span>
          <span className="mm-sonar__threshold mm-sonar__threshold--50" aria-hidden="true">p50</span>
          {markets.map((market, index) => {
            const percentile = benchmarkPercentile(market);
            const coverage = clamp(finite(market.coverage.coverage_pct) ?? 0, 0, 100);
            const baseLeft = 10 + coverage * .8;
            const unrankedIndex = unrankedIds.indexOf(market.market_id);
            const collisionX = percentile === null
              ? ((unrankedIndex % 6) - 2.5) * 2.6
              : ((index % 3) - 1) * 1.2;
            const collisionY = percentile === null
              ? Math.floor(unrankedIndex / 6) * 7
              : (((index * 2) % 5) - 2) * .65;
            const left = clamp(baseLeft + collisionX, 7, 93);
            const top = percentile === null
              ? 82 + collisionY
              : clamp(8 + (100 - clamp(percentile, 0, 100)) * .72 + collisionY, 7, 81);
            return (
              <button
                type="button"
                key={market.market_id}
                className={`mm-sonar__point mm-sonar__point--${pressureTone(percentile)}${market.market_id === selectedId ? " is-selected" : ""}`}
                style={{ left: left + "%", top: top + "%", zIndex: 20 + markets.length - index }}
                onClick={() => onOpen(market.market_id)}
                aria-label={`${market.display_name}: ${percentile === null ? "history building" : `own-history percentile ${percentile.toFixed(1)}`}, ${coverage.toFixed(1)} percent coverage`}
              >
                <b>{market.currency}</b><span>{percentile === null ? "n/a" : "p" + percentile.toFixed(0)}</span>
              </button>
            );
          })}
          <span className="mm-sonar__dock">history building / unavailable rank</span>
        </div>
        <ol className="mm-sonar__ranking" aria-label="Ranked market pressure">
          {ranked.slice(0, 6).map((market, index) => {
            const percentile = benchmarkPercentile(market);
            return (
              <li key={market.market_id}>
                <button type="button" onClick={() => onOpen(market.market_id)}>
                  <span>{index + 1}</span>
                  <b>{market.currency}</b>
                  <i>{percentile === null ? "Unavailable" : "p" + percentile.toFixed(1)}</i>
                  <small>{pressureLabel(percentile)}</small>
                </button>
              </li>
            );
          })}
          {ranked.length === 0 && <li className="mm-sonar__none">No non-stale benchmark has enough history to rank.</li>}
        </ol>
      </div>
    </figure>
  );
}

function CoverageLanes({ markets }: { markets: MoneyMarket[] }) {
  return (
    <section className="mm-lanes" aria-labelledby="mm-lanes-title">
      <header><h2 id="mm-lanes-title">What Seiche can actually see</h2><p className="x-under">Evidence depth</p></header>
      <div>
        {markets.map((market) => {
          const total = Math.max(market.coverage.declared_instruments || market.metrics.length, 1);
          const available = market.coverage.public_available || 0;
          const derived = market.coverage.derived_context || 0;
          const restricted = (market.coverage.restricted || 0) + (market.coverage.unavailable || 0);
          return (
            <div className="mm-lane" key={market.market_id}>
              <b>{market.currency}</b>
              <div className="mm-lane__bar" aria-label={`${market.display_name}: ${available} public, ${derived} derived, ${restricted} missing or restricted`}>
                <i className="is-public" style={{ width: `${100 * available / total}%` }} />
                <i className="is-derived" style={{ width: `${100 * derived / total}%` }} />
                <i className="is-gap" style={{ width: `${100 * restricted / total}%` }} />
              </div>
              <span>{available}/{total}</span>
            </div>
          );
        })}
      </div>
      <footer><span><i className="is-public" /> public</span><span><i className="is-derived" /> derived context</span><span><i className="is-gap" /> restricted / unavailable</span></footer>
    </section>
  );
}

function parseHarbors(value: unknown): HarborsEngine | null {
  if (!isRecord(value)) return null;
  return value as unknown as HarborsEngine;
}

/** Why no transmission score is shown, in the terms of the board's actual state. */
export function transmissionGap(board: BoardState, engine: HarborsEngine | null): string {
  if (board === "withheld" || engine?.category === "source_rights_restricted") {
    return "Transmission scores are withheld under Seiche’s 2026-10-28 source-rights policy. They come from the legacy Harbors engine in the funding board, which is withheld while its source reuse rights are qualified, and Seiche does not reconstruct them. A withheld score is not a calm reading.";
  }
  if (board === "not_loaded") {
    return "Transmission scores come from the funding board, which has not loaded on this page, so they are not assessed. A missing score is not a calm reading.";
  }
  if (!engine || engine.ok === false) {
    return "This snapshot carries no Harbors transmission engine" + (engine?.reason ? ` (${engine.reason})` : "") + ", so no score is shown. A missing score is not a calm reading.";
  }
  return "The global transmission engine is still accruing enough local history.";
}

function referenceGap(references: EcbReferenceState, currency: string): string {
  if (references.status === "ready") return `no ECB reference for ${currency}`;
  if (references.status === "error") return "ECB reference unavailable";
  return "ECB reference loading";
}

function TransmissionInputs({
  markets,
  references,
  onRetry,
}: {
  markets: MoneyMarket[];
  references: EcbReferenceState;
  onRetry: () => void;
}) {
  const crosses = references.status === "ready" ? references.data.crosses : [];
  const rows = transmissionInputs<MoneyMarketMetric>(markets, crosses);
  return (
    <div className="mm-transmission">
      <p className="mm-transmission__lead">What is available instead: each market’s ECB reference cross against the US dollar and its public local rate, side by side and never blended into a score.</p>
      {references.status === "error" && (
        <p className="mm-transmission__state" role="status">
          ECB reference rates could not be read ({references.message}). Local rates below are unaffected.
          <button type="button" onClick={onRetry}>Retry</button>
        </p>
      )}
      {rows.length > 0 ? (
        <div className="mm-transmission__wrap">
          <table className="mm-transmission__table">
            <caption>Rights-cleared transmission inputs by market. US dollar is the reference currency; China has its own desk.</caption>
            <thead><tr><th scope="col">Market</th><th scope="col">vs USD, 60 obs</th><th scope="col">Volatility, 20 obs</th><th scope="col">Local rate</th></tr></thead>
            <tbody>
              {rows.map((row) => {
                const cross = row.cross;
                const rate = row.localRate;
                const rateChange = finite(rate?.change_20_observations);
                return (
                  <tr key={row.marketId}>
                    <th scope="row"><b>{row.currency}</b><span>{row.name}</span></th>
                    <td>
                      {cross ? <>
                        <strong>{cross.change60 === null ? "n/a" : signedPercent(cross.change60)}</strong>
                        <span>{cross.change60 === null ? "fewer than 61 observations" : currencyDirection(row.currency, cross.change60)}</span>
                        <small>ECB · {cross.status} · {cross.asof}</small>
                      </> : <span>{referenceGap(references, row.currency)}</span>}
                    </td>
                    <td>
                      {cross ? <>
                        <strong>{cross.vol20 === null ? "n/a" : cross.vol20.toFixed(2) + "%"}</strong>
                        <span>annualized, last 20 obs</span>
                      </> : <span>{referenceGap(references, row.currency)}</span>}
                    </td>
                    <td>
                      {rate ? <>
                        <strong>{rate.label} {fmt(rate.value, rate.unit)}</strong>
                        <span>{rateChange === null ? "20-obs change unavailable" : fmt(rateChange, rate.change_unit || rate.unit, true) + " over 20 obs"}</span>
                        <small>{formatCadence(rate.cadence)} · {statusLabel(rate)} · {rate.asof}</small>
                      </> : <span>no public local rate</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mm-transmission__state" role="status">
          {references.status === "idle" || references.status === "loading"
            ? "Reading ECB reference rates."
            : "No market in this atlas has a public local rate or an ECB reference cross."}
        </p>
      )}
    </div>
  );
}

export function HarborPressure({
  engine,
  excludedHarbors = [],
  board,
  markets,
  references,
  onRetryReferences,
}: {
  engine: HarborsEngine | null;
  excludedHarbors?: string[];
  board: BoardState;
  markets: MoneyMarket[];
  references: EcbReferenceState;
  onRetryReferences: () => void;
}) {
  const harbors = (engine?.harbors || [])
    .filter((harbor) => !excludedHarbors.includes(harbor.harbor || ""))
    .filter((harbor) => finite(harbor.stress) !== null)
    .sort((left, right) => (finite(right.stress) || 0) - (finite(left.stress) || 0));
  return (
    <section className="mm-harbor-pressure" aria-labelledby="mm-harbor-pressure-title">
      <header><h2 id="mm-harbor-pressure-title">Local tightening, FX and volatility</h2><p className="x-under">Transmission check</p></header>
      {harbors.length > 0 ? (
        <div>
          {harbors.map((harbor) => {
            const stress = clamp(finite(harbor.stress) || 0, 0, 100);
            return (
              <article key={harbor.harbor}>
                <div><b>{harbor.harbor}</b><span>{harbor.regime || "history building"}</span></div>
                <div className="mm-harbor-pressure__bar"><i style={{ width: stress + "%" }} /></div>
                <strong>{stress.toFixed(0)}</strong>
                <small>{harbor.rate?.chg_6m_bp == null ? "rate change unavailable" : fmt(harbor.rate.chg_6m_bp, "bp", true)} · {harbor.fx?.chg_60d_pct == null ? "FX unavailable" : fmt(harbor.fx.chg_60d_pct, "%", true) + " FX / 60d"}</small>
              </article>
            );
          })}
        </div>
      ) : <>
        <p className="mm-inline-gap" role="status">{transmissionGap(board, engine)}</p>
        <TransmissionInputs markets={markets} references={references} onRetry={onRetryReferences} />
      </>}
      <footer>{harbors.length > 0
        ? "Each score is a blend of that harbor’s own FX volatility, FX direction and six-month rate change. Missing components reweight the blend; they never count as calm."
        : "ECB crosses are reference rates quoted as local currency per US dollar, so a positive change means the local currency weakened. Windows count ECB or local observations, not calendar days. A local rate is the market’s public traded benchmark, or its policy rate when no benchmark is public."}</footer>
    </section>
  );
}

function joinedRateHistory(market: MoneyMarket): {
  rows: (string | number | null)[][];
  metrics: MoneyMarketMetric[];
} {
  const metrics = market.metrics
    .filter((metric) => metric.unit === "%" && historyRows(metric).length >= 2)
    .slice(0, 5);
  const byDate = new Map<string, Map<string, number>>();
  for (const metric of metrics) {
    for (const row of historyRows(metric)) {
      const date = String(row[0]);
      const value = finite(row[1]);
      if (value === null) continue;
      const values = byDate.get(date) || new Map<string, number>();
      values.set(metric.id, value);
      byDate.set(date, values);
    }
  }
  const rows = [...byDate.entries()]
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([date, values]) => [date, ...metrics.map((metric) => values.get(metric.id) ?? null)]);
  return { rows, metrics };
}

function DistributionPlot({ metric }: { metric: MoneyMarketMetric | null | undefined }) {
  const rows = historyRows(metric);
  const values = rows.map((row) => finite(row[1])).filter((value): value is number => value !== null);
  if (values.length < 5) {
    return <div className="mm-chart-gap mm-chart-gap--compact"><b>Distribution still forming</b><span>At least five public native observations are needed for a shape read.</span></div>;
  }
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = Math.max(high - low, Math.abs(high || 1) * .001);
  const binCount = Math.min(14, Math.max(6, Math.round(Math.sqrt(values.length))));
  const bins = Array.from({ length: binCount }, () => 0);
  values.forEach((value) => {
    const index = Math.min(binCount - 1, Math.floor((value - low) / span * binCount));
    bins[index] += 1;
  });
  const maxBin = Math.max(...bins, 1);
  const latest = values[values.length - 1];
  const latestX = 34 + (latest - low) / span * 532;
  return (
    <figure className="mm-distribution" aria-labelledby="mm-distribution-title">
      <figcaption><h3 id="mm-distribution-title">Where the current print sits</h3><p className="x-under">Empirical shape</p><p>{values.length} public native observations; bars count observations, not probability.</p></figcaption>
      <svg viewBox="0 0 600 210" role="img" aria-label={`${metric?.label || "Benchmark"} distribution from ${fmt(low, metric?.unit)} to ${fmt(high, metric?.unit)}; latest ${fmt(latest, metric?.unit)}`}>
        <line x1="34" y1="176" x2="566" y2="176" className="mm-distribution__axis" />
        {bins.map((count, index) => {
          const width = 532 / binCount - 4;
          const height = 132 * count / maxBin;
          return <rect key={index} x={36 + index * (532 / binCount)} y={176 - height} width={width} height={height} rx="2" className="mm-distribution__bar" />;
        })}
        <line x1={latestX} y1="30" x2={latestX} y2="183" className="mm-distribution__latest" />
        <text x={latestX} y="20" textAnchor="middle" className="mm-distribution__label">Latest</text>
        <text x="34" y="202" className="mm-distribution__tick">{fmt(low, metric?.unit)}</text>
        <text x="566" y="202" textAnchor="end" className="mm-distribution__tick">{fmt(high, metric?.unit)}</text>
      </svg>
    </figure>
  );
}

function MomentumTable({ market }: { market: MoneyMarket }) {
  const rows = market.metrics.filter((metric) => mayShowStatistics(metric));
  return (
    <div className="mm-momentum">
      <header><h3>Level, movement and instability</h3><p className="x-under">Multi-horizon read</p></header>
      <div className="mm-table-wrap">
        <table className="mm-table">
          <caption>Momentum and distribution diagnostics for {market.display_name}</caption>
          <thead><tr><th scope="col">Instrument</th><th scope="col">1 obs</th><th scope="col">5 obs</th><th scope="col">20 obs</th><th scope="col">Robust z</th><th scope="col">Percentile</th><th scope="col">20-observation volatility</th></tr></thead>
          <tbody>
            {rows.map((metric) => (
              <tr key={metric.id}>
                <th scope="row"><b>{metric.label}</b><span>{formatCadence(metric.cadence)}</span></th>
                <td>{fmt(metric.change_1_observation, metric.change_unit || metric.unit, true)}</td>
                <td>{fmt(metric.change_5_observations, metric.change_unit || metric.unit, true)}</td>
                <td>{fmt(metric.change_20_observations, metric.change_unit || metric.unit, true)}</td>
                <td>{fmt(ownZ(metric), "z", true)}</td>
                <td>{ownPercentile(metric) === null ? "Unavailable" : "p" + ownPercentile(metric)?.toFixed(1)}</td>
                <td>{fmt(metric.change_vol_20_annualized, metric.change_vol_unit)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function cnyReferenceGap(references: EcbReferenceState): { title: string; detail: string } {
  if (references.status === "error") {
    return { title: "ECB reference rate unavailable", detail: `The reference-rate request failed (${references.message}). No direction is inferred from a missing currency series.` };
  }
  if (references.status === "ready") {
    return { title: "ECB USD/CNY reference not served", detail: "The workbench returned no rights-cleared USD/CNY row. No direction is inferred from a missing currency series." };
  }
  return { title: "Reading the ECB reference rate", detail: "The CNY leg appears once the ECB reference cross arrives." };
}

function renminbiMove(change: number): string {
  if (change > 0) return "the renminbi weakened against the dollar";
  if (change < 0) return "the renminbi strengthened against the dollar";
  return "the renminbi was unchanged against the dollar";
}

export function ChinaDesk({
  market,
  onOpenLab,
  references,
  onRetryReferences,
}: {
  market: MoneyMarket | null;
  onOpenLab: () => void;
  references: EcbReferenceState;
  onRetryReferences: () => void;
}) {
  // The CNY leg is the ECB reference cross: Federal Reserve H.10 values stay withheld.
  const cny = references.status === "ready" ? references.data.cny : null;
  const cnyGap = cnyReferenceGap(references);
  const benchmark = market ? comparisonBenchmark(market) : null;
  const unsecuredRate = market?.metrics.find((metric) => metric.id.includes("SHIBOR")) || null;
  const securedRate = market?.metrics.find((metric) => metric.id.includes("FDR007")) || null;
  const canonicalCoverage = clamp(finite(market?.coverage.coverage_pct) || 0, 0, 100);
  return (
    <div className="mm-china-desk">
      <section className="mm-china-thesis">
        <div>
          <h2>China is a three-valve system.</h2>
          <p className="x-under">China's cash market</p>
          <p>Read unsecured cash, secured funding and the currency together. No one line is allowed to impersonate the whole market.</p>
        </div>
        <div className="mm-china-thesis__mark" aria-hidden="true"><i /><i /><i /><b>CNY</b></div>
      </section>

      <section className="mm-china-pulse" aria-label="Latest China money-market readings">
        <article><span>Unsecured cash</span><strong>{isPublicValue(unsecuredRate) ? fmt(unsecuredRate?.value, unsecuredRate?.unit) : "Withheld"}</strong><p>{unsecuredRate?.label || "SHIBOR overnight"}</p><small>{statusLabel(unsecuredRate)}</small></article>
        <article><span>Secured 7-day fixing</span><strong>{isPublicValue(securedRate) ? fmt(securedRate?.value, securedRate?.unit) : "Withheld"}</strong><p>{securedRate?.label || "FDR007"}</p><small>{statusLabel(securedRate)}</small></article>
        <article><span>Rate evidence</span><strong>{[unsecuredRate, securedRate].filter((metric) => (metric?.availability || "").toUpperCase() === "RESTRICTED").length} / 2</strong><p>fixings rights-restricted</p><small>metadata only · never treated as calm</small></article>
        <article>
          <span>CNY, 60 ECB observations</span>
          <strong>{cny ? (cny.change60 === null ? "n/a" : signedPercent(cny.change60)) : references.status === "error" ? "Unavailable" : "Loading"}</strong>
          <p>{cny
            ? `${cny.value.toFixed(4)} CNY per USD on ${cny.asof}; ${cny.vol20 === null ? "20-observation volatility unavailable" : cny.vol20.toFixed(2) + "% annualized volatility over the last 20 observations"}`
            : cnyGap.title}</p>
          <small>{cny
            ? `ECB reference · ${cny.status}${cny.change60From ? ` · since ${cny.change60From}` : ""}`
            : "no direction inferred from a missing series"}</small>
        </article>
        <article><span>Composite pressure</span><strong>Withheld</strong><p>rights-cleared projection pending</p><small>no legacy rate blend reused</small></article>
      </section>

      <div className="mm-china-chart-grid">
        <article className="mm-analysis-panel mm-analysis-panel--wide">
          <header><h3>A score needs a rights-cleared rate leg</h3><p className="x-under">Valve 1, composite pressure</p><p>The legacy Harbor blend can incorporate restricted CFETS changes. Seiche does not reuse that blend here; this slot remains empty until the server publishes an approved projection.</p></header>
          <div className="mm-china-pressure-plot is-missing" role="img" aria-label={`China composite pressure is not published; canonical public raw coverage is ${canonicalCoverage.toFixed(0)} percent`}>
            <div className="mm-china-pressure-plot__scale"><i /><em className="at-25">25</em><em className="at-50">50</em><em className="at-75">75</em><strong>Not published</strong></div>
            <div className="mm-china-pressure-plot__coverage"><span>Canonical raw coverage</span><i><b style={{ width: canonicalCoverage + "%" }} /></i><strong>{canonicalCoverage.toFixed(0)}%</strong></div>
            <p>Restricted evidence is not converted into an apparently calm score. The CNY valve below remains available because it comes from a separate public series.</p>
          </div>
        </article>
        <article className="mm-analysis-panel">
          <header><h3>The currency pressure release</h3><p className="x-under">Valve 2, the currency</p><p>ECB reference rate for CNY per US dollar, crossed through the euro on shared dates. Up means a weaker renminbi.</p></header>
          {cny && cny.history.length >= 2
            ? <Chart rows={cny.history} series={[{ label: "CNY per USD, ECB reference", color: P.erosion }]} height={230} yLabel="CNY per USD" source="ECB euro reference rates; USD/CNY cross by Seiche" asOf={cny.asof} note={`${cny.history.length} ECB observations from ${cny.history[0][0]} to ${cny.asof}; reference rates, not executable quotes or the PBoC central parity`} />
            : <div className="mm-chart-gap mm-chart-gap--compact">
              <b>{cny ? "ECB history unavailable" : cnyGap.title}</b>
              <span>{cny ? "The latest reference rate is shown above; its history did not reach this view, so no chart is drawn." : cnyGap.detail}</span>
              {references.status === "error" && <button type="button" onClick={onRetryReferences}>Retry the reference rate</button>}
            </div>}
        </article>
        <article className="mm-analysis-panel">
          <header><h3>The canonical China pack stays deliberately sparse</h3><p className="x-under">Valve 3, the right to show it</p><p>Availability is a data fact. Restricted or missing instruments cannot be turned into a calm reading.</p></header>
          <div className="mm-rights-map" aria-label="China canonical instrument availability">
            {(market?.metrics || []).map((metric) => <div key={metric.id}><b>{metric.label}</b><i className={`is-${(metric.availability || "unavailable").toLowerCase()}`} /><span>{statusLabel(metric)}</span></div>)}
            {(market?.metrics.length || 0) === 0 && <p>No canonical China instrument register reached this snapshot.</p>}
          </div>
        </article>
      </div>

      <section className="mm-china-interpretation">
        <article><h3>Is unsecured cash repricing?</h3><p className="x-under">Price</p><p>{isPublicValue(unsecuredRate) ? `${unsecuredRate?.label || "The unsecured fixing"} is public in the canonical pack; its native changes appear in the Market Lab.` : "The exact fixing and its rate changes stay withheld under the canonical source terms, so Seiche leaves the direction open."}</p></article>
        <article><h3>Does secured funding confirm it?</h3><p className="x-under">Collateral</p><p>{isPublicValue(securedRate) ? "The FDR007 fixing is public, but it still cannot be subtracted from a different-tenor unsecured contract as if the two matched." : "FDR007, a fixing calculated from underlying DR007 transactions, is registered as secured seven-day evidence, but its exact quote is rights-restricted. Missing confirmation is shown as missing, not as an easy collateral market."}</p></article>
        <article><h3>Is pressure escaping through CNY?</h3><p className="x-under">The outside valve</p><p>{cny && cny.change60 !== null
          ? `USD/CNY moved ${signedPercent(cny.change60)} over the last 60 ECB observations${cny.change60From ? ` (${cny.change60From} to ${cny.asof})` : ""}, so ${renminbiMove(cny.change60)}. `
            + (cny.vol20 === null
              ? "Volatility over the last 20 observations is unavailable. "
              : `Annualized volatility over the last 20 observations${cny.window20From ? ` (from ${cny.window20From})` : ""} is ${cny.vol20.toFixed(2)}%. `)
            + "A reference-rate move is context, not a stress score."
          : "The ECB currency leg is unavailable, so Seiche leaves the direction open."}</p></article>
        <article className="mm-counter"><h3>Policy and calendar can dominate.</h3><p className="x-under">Countercase</p><p>Tax dates, holiday liquidity operations, reserve requirements and benchmark changes can move one valve without producing broad funding stress.</p></article>
      </section>

      {market && (
        <section className="mm-china-atlas">
          <div><h3>{market.display_name}</h3><p className="x-under">Canonical CNY pack</p><p>{market.plain_language || "The canonical pack is still building a rights-cleared history."}</p></div>
          <div><strong>{benchmarkPercentile(market) === null ? "rank pending" : "p" + benchmarkPercentile(market)?.toFixed(1)}</strong><small>{fmt(market.coverage.coverage_pct, "%")} public raw coverage</small><button type="button" onClick={onOpenLab}>Open the CNY market lab →</button></div>
        </section>
      )}
    </div>
  );
}

function UsdDesk({ engine }: { engine: UsdMoneyMarketEngine }) {
  const [sectionId, setSectionId] = useState(engine.sections[0]?.id || "");
  useEffect(() => {
    if (!engine.sections.some((section) => section.id === sectionId)) {
      setSectionId(engine.sections[0]?.id || "");
    }
  }, [engine, sectionId]);
  const section = engine.sections.find((item) => item.id === sectionId) || engine.sections[0];
  if (!section) return null;
  const sources = engine.source_metadata || engine.sources || [];
  const counter = prose(engine.countercase);
  const suppliedNotices = readLegalNotices(engine.legal_notices);
  const legalNotices = suppliedNotices.length > 0 ? suppliedNotices : [NY_FED_FALLBACK_NOTICE];
  const deskAsOf = engine.freshness?.desk_asof || engine.asof;
  const evaluationAsOf = engine.freshness?.evaluation_asof;
  const regimeState = (engine.regime?.state || "CANNOT_ASSESS").replaceAll("_", " ");
  const staleMetrics = engine.sections.reduce(
    (count, item) => count + item.metrics.filter((metric) => metric.freshness?.toLowerCase() === "stale").length,
    0,
  );
  const adjustedPercentile = finite(engine.regime?.worst_stress_percentile);
  const rawPercentile = finite(engine.regime?.raw_worst_stress_percentile);
  const familySize = finite(engine.regime?.familywise_adjustment?.eligible_hypotheses);
  const regimeNote = adjustedPercentile === null
    ? staleMetrics > 0
      ? `${staleMetrics} stale ${staleMetrics === 1 ? "card stays" : "cards stay"} visible · excluded from regime`
      : "history threshold not met"
    : `family-wise adjusted p${adjustedPercentile.toFixed(1)}`
      + (rawPercentile === null ? "" : ` · raw max p${rawPercentile.toFixed(1)}`)
      + (familySize === null ? "" : ` · ${familySize} eligible channels`)
      + (staleMetrics > 0 ? " · stale cards excluded" : "");
  return (
    <section className="mm-usd-desk" aria-labelledby="mm-usd-heading">
      <SectionHead
        eyebrow="The dollar market, instrument by instrument"
        title="Inside the dollar clearing stack"
        note="Descriptive context only: the regime uses a family-wise-adjusted rank; stale cards and slow policy-driven liquidity stocks stay visible but cannot set it."
        titleId="mm-usd-heading"
      />
      <div className="mm-usd-status">
        <div>
          <span>Descriptive regime</span>
          <strong>{regimeState}</strong>
          <small>{regimeNote}</small>
        </div>
        <div>
          <span>Metric coverage</span>
          <strong>{fmt(engine.coverage?.coverage_pct, "%")}</strong>
          <small>{engine.coverage?.available_metrics ?? "Unavailable"} / {engine.coverage?.total_metrics ?? "Unavailable"} cards available</small>
        </div>
        <div>
          <span>Desk clock</span>
          <strong>{shortDate(deskAsOf)}</strong>
          <small>evidence through · {evaluationAsOf ? `evaluated on ${shortDate(evaluationAsOf)}` : "evaluation date not supplied"}</small>
        </div>
      </div>
      <div className="mm-read-grid mm-read-grid--compact">
        <article><span>In simple language</span><p>{engine.plain_language || "No plain-language reading is available."}</p></article>
        <article><span>Quant read</span><p>{engine.quant_read || "No scaled reading is available."}</p></article>
        <article className="mm-counter"><span>Countercase</span><p>{counter || "No independent counterweight has enough history."}</p></article>
      </div>
      <nav className="mm-section-tabs" aria-label="USD money-market sections">
        {engine.sections.map((item) => (
          <button
            key={item.id}
            type="button"
            className={item.id === section.id ? "is-active" : ""}
            aria-pressed={item.id === section.id}
            onClick={() => setSectionId(item.id)}
          >
            <span>{item.label}</span>
            <small>{item.available_metrics ?? "Unavailable"}/{item.total_metrics ?? item.metrics.length}</small>
          </button>
        ))}
      </nav>
      <div className="mm-subsection-intro">
        <div><StatusPill value={section.status} /><strong>{section.label}</strong></div>
        <p>{section.plain_language || "Each card keeps its native clock and exact-date alignment."}</p>
      </div>
      <UsdChartShelf engine={engine} sectionId={section.id} />
      <MetricTable metrics={section.metrics} caption={section.label + " metrics"} />
      <details className="mm-disclosure" open>
        <summary>USD source clock, formulas and guardrails</summary>
        <div className="mm-disclosure__grid">
          <div className="mm-table-wrap">
            <table className="mm-table mm-table--sources">
              <caption>USD source freshness</caption>
              <thead><tr><th scope="col">Source</th><th scope="col">Cadence</th><th scope="col">As of</th><th scope="col">Freshness</th></tr></thead>
              <tbody>
                {sources.map((source, index) => (
                  <tr key={source.id || String(index)}>
                    <th scope="row">
                      <b>{source.label || source.id || "source"}</b>
                      <span>{source.publisher || source.series || ""}</span>
                    </th>
                    <td>{formatCadence(source.cadence)}</td>
                    <td>{shortDate(source.asof)}</td>
                    <td>
                      <StatusPill value={source.freshness || (source.available ? "available" : "unavailable")} />
                      {finite(source.age_days_vs_evaluation_asof) !== null && <span>{finite(source.age_days_vs_evaluation_asof)}d old when evaluated</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mm-formulas">
            <h3>Formula register</h3>
            {(engine.formulas || []).map((formula, index) => (
              <div key={formula.id || String(index)}>
                <b>{formula.id || "formula"}</b>
                <code>{formula.expression || "not supplied"}</code>
                <small>{[formula.alignment, formula.unit].filter(Boolean).join(" · ")}</small>
              </div>
            ))}
          </div>
        </div>
        <ul className="mm-caveats">
          {(engine.caveats || []).map((caveat) => <li key={caveat}>{caveat}</li>)}
        </ul>
      </details>
      <LegalNoticePanel notices={legalNotices} title="USD source terms and independence" />
    </section>
  );
}

function deskRegime(board: BoardState): { state: string; note: string } {
  if (board === "withheld") {
    return { state: "WITHHELD", note: "Set by the overview engine, which is withheld with the funding board under the 2026-10-28 source-rights policy. A withheld regime is not a calm reading." };
  }
  if (board === "not_loaded") {
    return { state: "NOT ASSESSED", note: "Set by the overview engine, which has not loaded on this page. A missing regime is not a calm reading." };
  }
  return { state: "NOT ASSESSED", note: "This snapshot carries no overview USD engine. A missing regime is not a calm reading." };
}

const PANE_LABELS: Record<string, string> = { "%": "rate (%)", bp: "spread (bp)", $B: "amount ($B)" };

/** The dollar clearing stack from the atlas's US pack, used when the overview engine is unavailable. */
export function UsdAtlasDesk({
  market,
  generatedAt,
  board,
  notices,
}: {
  market: MoneyMarket | null;
  generatedAt?: string;
  board: BoardState;
  notices: LegalNotice[];
}) {
  const desk = useMemo(() => usdAtlasDesk(market), [market]);
  const [sectionId, setSectionId] = useState("");
  const section = desk?.sections.find((item) => item.id === sectionId) || desk?.sections[0];
  const regime = deskRegime(board);
  const head = (
    <SectionHead
      eyebrow="USD MICROSTRUCTURE / GLOBAL ATLAS"
      title="Inside the dollar clearing stack"
      note="Built from the US observations the global atlas serves with redistribution allowed. Each row keeps its own observation date and source; withheld inputs stay listed without values."
      titleId="mm-usd-heading"
    />
  );
  if (!desk || !section) {
    return (
      <section className="mm-usd-desk" aria-labelledby="mm-usd-heading">
        {head}
        <p className="mm-inline-gap" role="status">The global atlas returned no public dated US observation, so the dollar clearing stack cannot be shown. Missing evidence is not a calm reading.</p>
      </section>
    );
  }
  const panes = usdChartPanes(section.metrics);
  const counter = prose(market?.countercase);
  return (
    <section className="mm-usd-desk" aria-labelledby="mm-usd-heading">
      {head}
      <div className="mm-usd-status">
        <div>
          <span>Descriptive regime</span>
          <strong>{regime.state}</strong>
          <small>{regime.note}</small>
        </div>
        <div>
          <span>Public coverage</span>
          <strong>{desk.publicCount} / {desk.declaredCount}</strong>
          <small>declared US instruments with a public dated value; {desk.gaps.length} listed below as withheld or unavailable</small>
        </div>
        <div>
          <span>Latest observation</span>
          <strong>{desk.latestObservation || "not published"}</strong>
          <small>each row keeps its own date · atlas assembled {shortDate(generatedAt)} UTC</small>
        </div>
      </div>
      <div className="mm-read-grid mm-read-grid--compact">
        <article><span>In simple language</span><p>{market?.plain_language || "No plain-language reading is available."}</p></article>
        <article><span>Quant read</span><p>{market?.quant_read || "No scaled reading is available."}</p></article>
        <article className="mm-counter"><span>Countercase</span><p>{counter || "A policy-relative level alone does not establish stress."}</p></article>
      </div>
      <nav className="mm-section-tabs" aria-label="USD money-market sections">
        {desk.sections.map((item) => (
          <button
            key={item.id}
            type="button"
            className={item.id === section.id ? "is-active" : ""}
            aria-pressed={item.id === section.id}
            onClick={() => setSectionId(item.id)}
          >
            <span>{item.label}</span>
            <small>{item.metrics.length} public</small>
          </button>
        ))}
      </nav>
      <div className="mm-subsection-intro">
        <div><StatusPill value="public" /><strong>{section.label}</strong></div>
        <p>{section.plain}</p>
      </div>
      {panes.length > 0 && (
        <div className="mm-usd-charts" aria-label="USD section charts">
          {panes.map((pane) => (
            <article key={section.id + ":" + pane.key}>
              <header>
                <span>{PANE_LABELS[pane.unit] || pane.unit}</span>
                <h3>{pane.labels.join(" · ")}</h3>
              </header>
              <Chart
                key={section.id + ":" + pane.key}
                rows={pane.rows}
                series={pane.labels.map((label, index) => ({ label, color: CHART_COLORS[index % CHART_COLORS.length] }))}
                height={220}
                yLabel={PANE_LABELS[pane.unit] || pane.unit}
                source={pane.sources.join(" + ") + " via the Seiche global atlas"}
                asOf={pane.asof}
                note="native observation dates; gaps stay empty, nothing is interpolated"
              />
            </article>
          ))}
        </div>
      )}
      <MetricTable metrics={section.metrics as unknown as MoneyMarketMetric[]} caption={section.label + " metrics"} />
      <div className="mm-usd-gaps" aria-labelledby="mm-usd-gaps-title">
        <h3 id="mm-usd-gaps-title">Withheld and unavailable US inputs</h3>
        <p>Declared instruments without a public dated value. Their values are not shown or reconstructed, and their absence is not a calm reading.</p>
        <ul>
          {desk.gaps.map((gap) => (
            <li key={gap.id}>
              <b>{gap.label}</b>
              <span>{gap.role || "role not supplied"}</span>
              <small>{gap.state} · {formatCadence(gap.cadence)} · {gap.source || "source not supplied"}</small>
            </li>
          ))}
          {desk.gaps.length === 0 && <li><b>None</b><span>Every declared US instrument has a public dated value.</span></li>}
        </ul>
      </div>
      <details className="mm-disclosure">
        <summary>USD sources behind this desk</summary>
        <div className="mm-table-wrap">
          <table className="mm-table mm-table--sources">
            <caption>USD sources behind the public rows</caption>
            <thead><tr><th scope="col">Source adapter</th><th scope="col">Publisher host</th><th scope="col">Public rows</th><th scope="col">Latest observation</th></tr></thead>
            <tbody>
              {desk.sources.map((source) => (
                <tr key={source.source}>
                  <th scope="row"><b>{source.source}</b></th>
                  <td>{source.host || "not supplied"}</td>
                  <td>{source.rows}</td>
                  <td>{source.latest || "not published"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <LegalNoticePanel notices={notices} title="USD source terms and independence" />
    </section>
  );
}

export default function MoneyMarkets({ snap, boardWithheld = false }: Props) {
  const watch = useMoneyMarketWatchlist();
  const [watchedOnly, setWatchedOnly] = useState(() => watch.ids.length > 0);
  const usdEngine = useMemo(() => parseUsdEngine(snap.engines?.money_market), [snap.engines?.money_market]);
  const harborsEngine = useMemo(() => parseHarbors(snap.engines?.harbors), [snap.engines?.harbors]);
  const usdFallback = useMemo(
    () => usdEngine ? fallbackAtlas(usdEngine, snap.generated_at) : null,
    [usdEngine, snap.generated_at],
  );
  const activeRequest = useRef<{ controller: AbortController; timeout: number } | null>(null);
  const [liveAtlas, setLiveAtlas] = useState<MoneyMarketAtlas | null>(null);
  const { atlas, mode } = moneyMarketDisplay(liveAtlas, usdFallback);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const [view, setView] = useState<DeskView>(() => watch.ids.length ? "world" : "usd");
  const [region, setRegion] = useState("ALL");
  const [marketId, setMarketId] = useState("");
  const [expansionQuery, setExpansionQuery] = useState("");
  const hasChinaDesk = mode === "live" && Boolean(atlas?.markets.some((market) => market.market_id === "CN-CNY"));
  const board: BoardState = snap.engines ? "loaded" : boardWithheld ? "withheld" : "not_loaded";
  const [ecb, setEcb] = useState<EcbReferenceState>({ status: "idle" });
  const [ecbAttempt, setEcbAttempt] = useState(0);
  const ecbNeeded = view === "china" || view === "briefing";
  const ecbReady = ecb.status === "ready";

  useEffect(() => () => {
    const request = activeRequest.current;
    activeRequest.current = null;
    if (request) {
      window.clearTimeout(request.timeout);
      request.controller.abort();
    }
  }, []);

  useEffect(() => {
    // Snapshot refreshes may request new data, but must let an existing atlas finish.
    if (activeRequest.current) return;
    const controller = new AbortController();
    // The atlas is a large, uncached response (about 2 MB, 8-10 s to first byte). Measured browser
    // delivery reached 30-46 s, so a 25 s abort blanked every section; allow 90 s before giving up.
    const timeout = window.setTimeout(() => controller.abort(), 90000);
    const request = { controller, timeout };
    activeRequest.current = request;
    setLoading(true);
    setError(null);
    fetch(API_BASE + "/api/v2/money-markets", {
      headers: authHeaders(),
      credentials: "omit",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (response.status === 401) throw new Error("session expired");
        const contentType = response.headers.get("content-type") || "";
        if (!response.ok || !contentType.includes("json")) throw new Error("global atlas endpoint unavailable");
        const parsed = parseAtlas(await response.json());
        if (!parsed) throw new Error("global atlas returned an invalid contract");
        if (activeRequest.current !== request) return;
        setLiveAtlas(parsed);
      })
      .catch((reason: unknown) => {
        if (activeRequest.current !== request) return;
        if (controller.signal.aborted && reason instanceof DOMException && reason.name === "AbortError") {
          setError("global atlas timed out");
        } else {
          setError(reason instanceof Error ? reason.message : "global atlas unavailable");
        }
        setLiveAtlas(null);
      })
      .finally(() => {
        window.clearTimeout(timeout);
        if (activeRequest.current === request) {
          activeRequest.current = null;
          setLoading(false);
        }
      });
  }, [retryKey, usdFallback]);

  // The China desk and the briefing's transmission check share one ECB reference
  // request, made the first time either view opens. Daily reference rates need no polling.
  useEffect(() => {
    if (!ecbNeeded || ecbReady) return undefined;
    const controller = new AbortController();
    let timedOut = false;
    const timeout = window.setTimeout(() => { timedOut = true; controller.abort(); }, 30000);
    setEcb({ status: "loading" });
    fetch(`${API_BASE}/api/v2/market-workbench?${ECB_USD_CNY_QUERY}`, {
      credentials: "omit",
      signal: controller.signal,
      headers: { Accept: "application/json" },
    })
      .then(async (response) => {
        if (!response.ok || !(response.headers.get("content-type") || "").includes("json")) {
          throw new Error(`HTTP ${response.status}`);
        }
        const data = readEcbUsdReferences(await response.json());
        if (!data) throw new Error("unexpected response contract");
        setEcb({ status: "ready", data });
      })
      .catch((reason: unknown) => {
        if (controller.signal.aborted && !timedOut) return;
        setEcb({ status: "error", message: timedOut ? "timed out" : reason instanceof Error ? reason.message : "request failed" });
      })
      .finally(() => window.clearTimeout(timeout));
    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [ecbNeeded, ecbReady, ecbAttempt]);

  useEffect(() => {
    if (!atlas?.markets.length) return;
    setMarketId((current) => {
      if (atlas.markets.some((market) => market.market_id === current)) return current;
      return atlas.markets.find((market) => market.market_id === "US-USD")?.market_id
        || atlas.markets.find((market) => comparisonBenchmark(market))?.market_id
        || atlas.markets[0].market_id;
    });
  }, [atlas]);

  useEffect(() => {
    if (atlas && region !== "ALL" && !atlas.markets.some((market) => market.region === region)) {
      setRegion("ALL");
    }
  }, [atlas, region]);

  useEffect(() => {
    if (view === "china" && !hasChinaDesk) setView("briefing");
  }, [hasChinaDesk, view]);

  const regions = useMemo(
    () => atlas ? Array.from(new Set(atlas.markets.map((market) => market.region))).sort() : [],
    [atlas],
  );
  const visibleMarkets = useMemo(
    () => filterWatchedMarkets(atlas?.markets || [], watch.ids, watchedOnly, region),
    [atlas, region, watch.ids, watchedOnly],
  );
  const absentWatchIds = missingWatchedMarkets(atlas?.markets || [], watch.ids);
  const selected = atlas?.markets.find((market) => market.market_id === marketId)
    || visibleMarkets[0]
    || atlas?.markets[0]
    || null;

  useEffect(() => {
    if (!watchedOnly || !atlas || (view !== "world" && view !== "lab")) return;
    if (visibleMarkets.length && !visibleMarkets.some(market => market.market_id === marketId)) {
      setMarketId(visibleMarkets[0].market_id);
    } else if (!visibleMarkets.length && view === "lab") setView("world");
  }, [atlas, marketId, view, visibleMarkets, watchedOnly]);

  const selectRegion = (next: string) => {
    setRegion(next);
    if (!atlas || next === "ALL") return;
    const first = filterWatchedMarkets(atlas.markets, watch.ids, watchedOnly, next)[0];
    if (first && selected?.region !== next) setMarketId(first.market_id);
  };

  const selectedComparison = selected ? comparisonBenchmark(selected) : null;
  const selectedDerivedOnly = Boolean(selected && !selected.benchmark && isDerivedContext(selectedComparison));
  const rows = historyRows(selected?.benchmark);
  const methodologyEntries = Object.entries(atlas?.methodology || {});
  const adapters = publicAdapters(selected?.adapters);
  const selectedCountercase = prose(selected?.countercase);
  const globalCountercase = prose(atlas?.countercase);
  const strongest = prose(atlas?.strongest_divergence);
  const suppliedAtlasNotices = readLegalNotices(atlas?.legal_notices);
  const atlasLegalNotices = suppliedAtlasNotices.length > 0
    ? suppliedAtlasNotices
    : [GENERAL_INDEPENDENCE_NOTICE, NY_FED_FALLBACK_NOTICE];
  const usdNotices = suppliedAtlasNotices
    .filter((notice) => notice.title === "Source terms" || /federal reserve|treasury/i.test(notice.title));
  const usdAtlasNotices = usdNotices.length > 0 ? usdNotices : [GENERAL_INDEPENDENCE_NOTICE, NY_FED_FALLBACK_NOTICE];
  const visibleExpansion = useMemo(() => {
    const rows = atlas?.expansion_ledger || [];
    const query = expansionQuery.trim().toLowerCase();
    if (!query) return rows;
    return rows.filter((row) => Object.values(row).some(
      (value) => typeof value === "string" && value.toLowerCase().includes(query),
    ));
  }, [atlas?.expansion_ledger, expansionQuery]);
  const expansionVerificationLabel = useMemo(() => {
    const dates = [...new Set((atlas?.expansion_ledger || [])
      .map((row) => row.verified_on)
      .filter((value): value is string => Boolean(value)))]
      .sort();
    if (dates.length === 0) return "verification date unavailable";
    if (dates.length === 1) return "verified " + dates[0];
    return "verification dates " + dates[0] + " to " + dates[dates.length - 1];
  }, [atlas?.expansion_ledger]);
  const spreadRows = historyRows(selected?.policy_relative_spread);
  const rateHistory = selected ? joinedRateHistory(selected) : { rows: [], metrics: [] };
  const chinaMarket = atlas?.markets.find((market) => market.market_id === "CN-CNY") || null;
  const openMarket = (nextMarketId: string) => {
    setWatchedOnly(false);
    setRegion("ALL");
    setMarketId(nextMarketId);
    setView("lab");
  };
  const viewItems: Array<{ id: DeskView; label: string; note: string }> = [
    { id: "usd", label: "USD funding", note: "SOFR · reserves · cash balances" },
    { id: "briefing", label: "Briefing", note: "what matters now" },
    { id: "world", label: "World map", note: "compare clearing systems" },
    { id: "india", label: "India funding", note: "RBI liquidity · sovereign curve" },
    { id: "countries", label: "Country funding", note: "policy · funding · sovereign references" },
    { id: "lab", label: "Market lab", note: selected?.currency || "one market at a time" },
    ...(hasChinaDesk ? [{ id: "china" as DeskView, label: "China desk", note: "SHIBOR · FDR007 · CNY" }] : []),
    { id: "notes", label: "Data notes", note: "methods and coverage" },
  ];
  const declaredMarketCount = atlas?.coverage?.declared_markets ?? atlas?.markets.length;
  const clearingScope = declaredMarketCount === 1
    ? "One clearing system"
    : declaredMarketCount
      ? `${declaredMarketCount} clearing systems`
      : "Global clearing systems";

  return (
    <div
      className={`mm-shell mm-shell--${view}`}
      data-share-path={moneyMarketSharePath(selected?.market_id || "overview")}
    >
      <header className="mm-hero">
        <div className="mm-hero__copy">
          <h1>Where cash is tightening, and why.</h1>
          <p className="x-under">Money markets worldwide</p>
          <p>
            {clearingScope}, one evidence discipline. Seiche reads rates, collateral, liquidity and currency pressure in local conventions, then compares every market only with its own history.
          </p>
        </div>
        <div className="mm-hero__status">
          <StatusPill value={mode === "live" ? atlas?.status || "live" : mode === "usd-fallback" ? "USD fallback" : loading ? "loading" : "unavailable"} />
          <span>Atlas clock</span>
          <strong>{shortDate(atlas?.generated_at)}</strong>
          <small>
            {atlas?.coverage?.live_benchmarks ?? "Unavailable"} / {atlas?.coverage?.declared_markets ?? "Unavailable"} declared benchmarks live
            {(atlas?.coverage?.derived_context_benchmarks || 0) > 0 ? " · " + atlas?.coverage?.derived_context_benchmarks + " derived-only" : ""}
          </small>
        </div>
      </header>

      <nav className={`mm-view-nav mm-view-nav--${viewItems.length}`} aria-label="Money-market analysis views">
        {viewItems.map((item) => (
          <button
            type="button"
            key={item.id}
            className={view === item.id ? "is-active" : ""}
            aria-current={view === item.id ? "page" : undefined}
            onClick={() => setView(item.id)}
          >
            <b>{item.label}</b>
            <small>{item.note}</small>
          </button>
        ))}
      </nav>

      <section className="mm-watchlist" aria-labelledby="mm-watch-title">
        <div className="mm-watchlist__heading">
          <div><h2 id="mm-watch-title">Pick up where you left off.</h2><p className="x-under">Your research markets</p></div>
          <span>{watch.ids.length}/{MAX_WATCHED_MARKETS} watched</span>
        </div>
        <p>Keep a smaller set in view. Watching a market preserves its source status and publication clocks; it does not make missing or stale evidence current.</p>
        <div className="mm-watchlist__controls">
          <label><span>Watch a market</span><select aria-label="Watch a market" value="" disabled={!atlas}
            onChange={event => { if (event.target.value) watch.change(event.target.value, true); }}>
            <option value="">Choose a market…</option>
            {(atlas?.markets || []).filter(market => !watch.ids.includes(market.market_id)).map(market =>
              <option key={market.market_id} value={market.market_id}>{market.currency} · {market.display_name}</option>)}
          </select></label>
          <div role="group" aria-label="Research market scope" className="mm-watchlist__scope">
            <button type="button" aria-pressed={!watchedOnly} onClick={() => { setWatchedOnly(false); setView("world"); }}>All markets</button>
            <button type="button" aria-pressed={watchedOnly} onClick={() => { setWatchedOnly(true); setRegion("ALL"); setView("world"); }}>Watched markets</button>
          </div>
          <label className="mm-watchlist__remember"><input type="checkbox" checked={watch.remembered}
            onChange={event => watch.remember(event.target.checked)} /> Remember market choices on this device</label>
          <button type="button" onClick={watch.clear} disabled={!watch.ids.length && !watch.remembered}>Clear watchlist</button>
        </div>
        <p className="mm-watchlist__notice" role="status" aria-live="polite">{watch.notice}</p>
        {watch.ids.length > 0 && <ul className="mm-watchlist__markets" aria-label="Watched market evidence states">
          {watch.ids.map(id => {
            const market = atlas?.markets.find(item => item.market_id === id);
            const benchmark = market ? comparisonBenchmark(market) : null;
            const benchmarkMetadata = benchmark?.redistribution_status?.toLowerCase() !== "prohibited";
            const missing = absentWatchIds.includes(id);
            return <li key={id} data-watched-market={id}>
              <div><strong>{market ? `${market.currency} · ${market.display_name}` : id}</strong>
                {loading && !market ? <p>Updating the atlas. Current presence and evidence status are not yet assessed.</p>
                  : missing ? <p>{mode === "live" ? "Not returned in the latest atlas. No previous reading is carried forward."
                    : mode === "usd-fallback" ? "Not present in the USD fallback. Global availability is not assessed."
                      : "Atlas unavailable. This market's current evidence cannot be assessed."}</p>
                    : <p><StatusPill value={market?.status || "not supplied"} /> <StatusPill value={benchmarkMetadata ? statusLabel(benchmark) : "metadata withheld"} />
                      <span>Benchmark observation: {benchmarkMetadata ? shortDate(benchmark?.asof) : "withheld"}</span>
                      {benchmarkMetadata && isDerivedContext(benchmark) && <span>Derived-only context; raw benchmark values remain withheld.</span>}</p>}
              </div>
              <div className="mm-watchlist__actions">
                {market && <button type="button" onClick={() => openMarket(id)} aria-label={`Open ${id} market lab`}>Open market lab</button>}
                <button type="button" onClick={() => watch.change(id, false)} aria-label={`Unwatch ${id}`}>Unwatch</button>
              </div>
            </li>;
          })}
        </ul>}
        {watchedOnly && !watch.ids.length && <p>No markets watched yet. Choose a market above or select All markets.</p>}
      </section>

      {mode === "usd-fallback" && (
        <div className="mm-mode-note" role="status">
          <div><b>{loading ? "Refreshing the global atlas." : "Global atlas unavailable."}</b> Showing the dated overview’s USD desk. Its observation dates remain unchanged; global availability is not assessed.{!loading && error ? ` ${error}.` : ""}</div>
          <button type="button" disabled={loading} onClick={() => setRetryKey((value) => value + 1)}>{loading ? "Refreshing" : "Retry global atlas"}</button>
        </div>
      )}

      {view === "usd" && <>
        <UsdFundingSummary snap={snap} atlas={liveAtlas} />
        {usdEngine
          ? <UsdDesk engine={usdEngine} />
          : liveAtlas && <UsdAtlasDesk
            market={liveAtlas.markets.find((market) => market.market_id === "US-USD") || null}
            generatedAt={liveAtlas.generated_at}
            board={board}
            notices={usdAtlasNotices}
          />}
      </>}

      {!atlas && (
        <section className="mm-empty" aria-live="polite">
          <span>{loading ? "Reading the money markets" : "Nothing safe to show instead"}</span>
          <h2>{loading ? "Reading native publication clocks…" : "The atlas cannot be assessed."}</h2>
          <p>{loading ? "Official observations remain blank until the contract arrives." : (error || "Neither the global atlas nor the USD overview desk is available. Missing evidence is not rendered as calm.")}</p>
          {!loading && <button type="button" onClick={() => setRetryKey((value) => value + 1)}>Retry endpoint</button>}
        </section>
      )}

      {atlas && selected && (
        <>
          {view === "briefing" && (
            <div className="mm-view-stage" role="region" aria-label="Money-market briefing">
              <section className="mm-global-read" aria-labelledby="mm-global-title">
                <div>
                  <h2 id="mm-global-title">{atlas.plain_language || "The declared markets remain visible, including their evidence gaps."}</h2>
                  <p className="x-under">The global read</p>
                </div>
                <div className="mm-global-read__detail">
                  <article><b>Quant boundary</b><p>{atlas.quant_read || "Comparisons use each benchmark’s own historical distribution."}</p></article>
                  <article><b>Strongest divergence</b><p>{strongest || "No benchmark has enough native history for a scaled divergence."}</p></article>
                  <article className="mm-counter"><b>Countercase</b><p>{globalCountercase || "A policy move or calendar turn can explain a local outlier."}</p></article>
                </div>
              </section>
              <PressureSonar markets={atlas.markets} selectedId={selected.market_id} onOpen={openMarket} />
              <div className="mm-brief-grid">
                <CoverageLanes markets={atlas.markets} />
                {mode === "live" && <HarborPressure
                  engine={harborsEngine}
                  excludedHarbors={["CHINA"]}
                  board={board}
                  markets={atlas.markets}
                  references={ecb}
                  onRetryReferences={() => setEcbAttempt((value) => value + 1)}
                />}
              </div>
              <section className="mm-brief-actions" aria-label="Continue the analysis">
                <button type="button" onClick={() => setView("world")}><span>Compare</span><b>See every clearing system</b><small>Pressure, coverage and native clock →</small></button>
                <button type="button" onClick={() => openMarket(selected.market_id)}><span>Diagnose</span><b>Open {selected.currency}</b><small>History, spread and distribution →</small></button>
                {hasChinaDesk && <button type="button" onClick={() => setView("china")}><span>Special situation</span><b>Read China’s three valves</b><small>SHIBOR, FDR007 and CNY →</small></button>}
              </section>
            </div>
          )}

          {(view === "world" || view === "lab") && <section className={`mm-selector${view === "lab" ? " mm-selector--lab" : ""}`} aria-labelledby="mm-selector-title">
            <div className="mm-selector__lead">
              <span id="mm-selector-title">{view === "lab" ? "Choose a market" : "Choose a clearing system"}</span>
              <p>{view === "lab" ? "Change the local market without leaving the analytical workspace." : "Tiles share a 0 to 100 own-history ladder. Raw rates remain local quotes and are never ranked as universal stress."}</p>
            </div>
            <div className="mm-region-tabs" role="group" aria-label="Filter markets by region">
              {["ALL", ...regions].map((item) => (
                <button
                  key={item}
                  type="button"
                  className={item === region ? "is-active" : ""}
                  aria-pressed={item === region}
                  onClick={() => selectRegion(item)}
                >
                  {item}
                </button>
              ))}
            </div>
            <label className="mm-market-select">
              <span>Market</span>
              <select value={visibleMarkets.some(market => market.market_id === selected.market_id) ? selected.market_id : ""} disabled={!visibleMarkets.length} onChange={(event) => setMarketId(event.target.value)}>
                {!visibleMarkets.some(market => market.market_id === selected.market_id) && <option value="">Choose a visible market</option>}
                {visibleMarkets.map((market) => (
                  <option value={market.market_id} key={market.market_id}>{market.currency} · {market.display_name}</option>
                ))}
              </select>
            </label>
            {!visibleMarkets.length && <p className="mm-watchlist__empty">No returned markets match this selection. Watched markets absent from the atlas remain listed above.</p>}
            <div className="mm-market-grid">
              {visibleMarkets.map((market) => (
                <MarketTile
                  key={market.market_id}
                  market={market}
                  selected={market.market_id === selected.market_id}
                  onSelect={() => view === "world" ? openMarket(market.market_id) : setMarketId(market.market_id)}
                />
              ))}
            </div>
          </section>}

          {view === "world" && visibleMarkets.length > 0 && (
            <div className="mm-view-stage" role="region" aria-label="Global money-market map">
              <PressureSonar markets={visibleMarkets} selectedId={selected.market_id} onOpen={openMarket} />
              <CoverageLanes markets={visibleMarkets} />
              <section className="mm-ledger mm-ledger--world" aria-labelledby="mm-world-register-title">
                <SectionHead eyebrow="Registered clearing systems" title="The live atlas, without unlike-rate ranking" note="Coverage and local-history pressure are comparable; raw levels and unlike tenors are not." titleId="mm-world-register-title" />
                <div className="mm-table-wrap">
                  <table className="mm-table mm-table--ledger">
                    <caption>Registered global money-market packs</caption>
                    <thead><tr><th scope="col">Market</th><th scope="col">Benchmark</th><th scope="col">Own history</th><th scope="col">Public evidence</th><th scope="col">Clock</th><th scope="col">Open</th></tr></thead>
                    <tbody>{visibleMarkets.map((market) => {
                      const benchmark = comparisonBenchmark(market);
                      const percentile = benchmarkPercentile(market);
                      return <tr key={market.market_id}>
                        <th scope="row"><b>{market.currency} · {market.display_name}</b><span>{market.region} · {market.market_id}</span></th>
                        <td><b>{benchmark?.label || "declared gap"}</b><span>{formatCadence(benchmark?.cadence)}</span></td>
                        <td><b>{percentile === null ? "building" : "p" + percentile.toFixed(1)}</b><span>{pressureLabel(percentile)}</span></td>
                        <td><b>{fmt(market.coverage.coverage_pct, "%")}</b><span>{market.coverage.public_available || 0}/{market.coverage.declared_instruments || market.metrics.length} public</span></td>
                        <td><StatusPill value={market.status} /></td>
                        <td><button type="button" className="mm-open-button" onClick={() => openMarket(market.market_id)}>Analyse →</button></td>
                      </tr>;
                    })}</tbody>
                  </table>
                </div>
              </section>
            </div>
          )}

          {view === "lab" && <>

          <section className="mm-local" aria-labelledby="mm-local-title">
            <header className="mm-local__head">
              <div>
                <span>{selected.region} / {selected.market_id}</span>
                <h2 id="mm-local-title">{selected.currency} · {selected.display_name}</h2>
                <p>{selected.policy_regime?.replaceAll("_", " ") || "policy regime not supplied"} · {selected.timezone || "timezone unavailable"} · {selected.settlement_calendar || "settlement calendar unavailable"}</p>
              </div>
              <div className="mm-local__chips">
                <StatusPill value={selected.status} />
                <span className="mm-state mm-state--neutral">{formatCadence(selectedComparison?.cadence)}</span>
                <span className="mm-state mm-state--neutral">{fmt(selected.coverage.coverage_pct, "%")} raw coverage</span>
                {(selected.coverage.derived_context || 0) > 0 && <span className="mm-state mm-state--restricted">{selected.coverage.derived_context} derived</span>}
                {(selected.coverage.restricted || 0) > 0 && <span className="mm-state mm-state--restricted">{selected.coverage.restricted} restricted</span>}
              </div>
            </header>

            <div className="mm-local__primary">
              <ClearingLadder market={selected} />
              <div className="mm-read-grid">
                <article><span>In simple language</span><p>{selected.plain_language || "No local benchmark observation is available."}</p></article>
                <article><span>Quant detail</span><p>{selected.quant_read || "The own-history distribution does not yet meet its minimum sample."}</p></article>
                <article className="mm-counter"><span>Countercase</span><p>{selectedCountercase || "A local move can reflect policy, a calendar turn, or a benchmark-method change."}</p></article>
                <article className="mm-coverage-card">
                  <span>Public raw coverage</span>
                  <strong>{fmt(selected.coverage.coverage_pct, "%")}</strong>
                  <div className="mm-coverage-bar" aria-label={fmt(selected.coverage.coverage_pct, "%") + " of declared instruments publicly available"}>
                    <i style={{ width: coverageWidth(selected.coverage.coverage_pct) }} />
                  </div>
                  <small>
                    {selected.coverage.public_available ?? 0} public · {selected.coverage.derived_context ?? 0} derived · {selected.coverage.restricted ?? 0} restricted · {selected.coverage.unavailable ?? 0} unavailable
                  </small>
                </article>
              </div>
            </div>
          </section>

          <section className="mm-lab-charts" aria-labelledby="mm-history-title">
            <SectionHead eyebrow="Market diagnostics" title="Level, policy gap, curve and distribution" note="Every chart keeps one unit and one native clock. Missing history remains an explicit gap." titleId="mm-history-title" />
            <div className="mm-lab-chart-grid">
              <article className="mm-analysis-panel mm-analysis-panel--wide">
                <header><h3>{selectedComparison?.label || "Benchmark history unavailable"}</h3><p className="x-under">Benchmark</p><p>No interpolation, upsampling or cross-market level comparison.</p></header>
                {rows.length >= 2 ? (
                  <Chart key={selected.market_id + ":" + selected.benchmark?.id} rows={rows} series={[{ label: selected.benchmark?.label || selected.currency, color: P.calm }]} height={260} yLabel={(selected.benchmark?.label || "local benchmark") + " (" + (selected.benchmark?.unit || "native") + ")"} source={selected.benchmark?.source || "Seiche official-source cache"} asOf={selected.benchmark?.asof} note={formatCadence(selected.benchmark?.cadence) + " observations; local convention only"} />
                ) : <div className="mm-chart-gap"><b>History not yet drawable</b><span>{isPublicValue(selected.benchmark) ? "The live print is available, but fewer than two public observations reached this payload." : selectedDerivedOnly ? "Only non-reversible statistics may be shown; the raw level and history remain withheld." : "The benchmark is restricted, unavailable or stale beyond a safe public reading."}</span></div>}
              </article>
              <article className="mm-analysis-panel">
                <header><h3>{selected.policy_relative_spread?.label || "Same-date policy gap"}</h3><p className="x-under">Policy gap</p><p>Exact event-date intersection only; no forward fill.</p></header>
                {spreadRows.length >= 2 ? <Chart rows={spreadRows} series={[{ label: selected.policy_relative_spread?.label || "Policy-relative spread", color: P.accentSoft }]} height={230} yLabel="policy-relative spread (bp)" refLine={{ value: 0, color: P.ghost, label: "at anchor" }} source="Seiche exact-date derivation" asOf={selected.policy_relative_spread?.asof} note={selected.policy_relative_spread?.alignment || "no forward fill"} /> : <div className="mm-chart-gap mm-chart-gap--compact"><b>Compatible policy gap unavailable</b><span>A missing exact-date intersection is not filled or inferred.</span></div>}
              </article>
              <article className="mm-analysis-panel"><DistributionPlot metric={selected.benchmark} /></article>
              <article className="mm-analysis-panel mm-analysis-panel--wide">
                <header><h3>Which part of the curve is moving?</h3><p className="x-under">Local rates</p><p>Only public rates quoted in percent share this axis; stocks, volumes and basis-point spreads stay out.</p></header>
                {rateHistory.rows.length >= 2 && rateHistory.metrics.length >= 2 ? <Chart rows={rateHistory.rows} series={rateHistory.metrics.map((metric, index) => ({ label: metric.label, color: CHART_COLORS[index % CHART_COLORS.length] }))} height={250} yLabel="local rates (%)" source="Seiche local instrument register" note="outer date grid with null gaps; no interpolation" /> : <div className="mm-chart-gap"><b>Multi-rate curve unavailable</b><span>At least two public local-rate histories are required. One line is never dressed up as a curve.</span></div>}
              </article>
            </div>
            <MomentumTable market={selected} />
          </section>

          <section className="mm-metrics" aria-labelledby="mm-metrics-title">
            <SectionHead
              eyebrow="Local instruments"
              title="Rates, facilities, liquidity and gaps"
              note="Every row states its native cadence. Restricted rows disclose the gap, never the value."
              titleId="mm-metrics-title"
            />
            <div>
              <MetricTable metrics={selected.metrics} caption={selected.display_name + " declared money-market instruments"} />
            </div>
          </section>

          {selected.market_id === "US-USD" && usdEngine && <UsdDesk engine={usdEngine} />}
          </>}

          {view === "china" && hasChinaDesk && <ChinaDesk
            market={chinaMarket}
            onOpenLab={() => openMarket("CN-CNY")}
            references={ecb}
            onRetryReferences={() => setEcbAttempt((value) => value + 1)}
          />}

          {view === "countries" && <CountryFunding data={atlas.country_funding} />}
          {view === "india" && <IndiaFunding data={atlas.markets.find(market => market.market_id === "IN-INR")?.funding_curve} />}

          {view === "notes" && <>
          <section className="mm-notes-intro">
            <div><h2>Trust the analysis without leaving Seiche.</h2><p className="x-under">The evidence room</p></div>
            <p>Publishers, clocks, rights limits, formulas and missing observations live here as product data, not as outbound reading assignments.</p>
            <label><span>Inspect market</span><select value={selected.market_id} onChange={(event) => setMarketId(event.target.value)}>{atlas.markets.map((market) => <option value={market.market_id} key={market.market_id}>{market.currency} · {market.display_name}</option>)}</select></label>
          </section>
          <section className="mm-evidence" aria-labelledby="mm-evidence-title">
            <SectionHead
              eyebrow="What may be published"
              title="Source clocks and known absences"
              note="Collector health is evidence metadata, not a market signal."
              titleId="mm-evidence-title"
            />
            <div className="mm-evidence__grid">
              <div className="mm-table-wrap">
                <table className="mm-table mm-table--sources">
                  <caption>Public source adapters for {selected.display_name}</caption>
                  <thead><tr><th scope="col">Adapter</th><th scope="col">Native clock</th><th scope="col">Run state</th><th scope="col">Next due</th></tr></thead>
                  <tbody>
                    {adapters.length > 0 ? adapters.map((adapter, index) => {
                      return (
                        <tr key={adapter.adapter_id || String(index)}>
                          <th scope="row">
                            <b>{adapter.adapter_id || "official source"}</b>
                            <span>{adapter.classification?.replaceAll("_", " ") || "public adapter"}</span>
                          </th>
                          <td>{formatCadence(adapter.expected_cadence)}</td>
                          <td><StatusPill value={adapter.last_run_status} /><small>{shortDate(adapter.last_finished_at)}</small></td>
                          <td>{shortDate(adapter.next_due)}</td>
                        </tr>
                      );
                    }) : (
                      <tr><td colSpan={4}>No public adapter run metadata is present in this payload.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
              <aside className="mm-gaps">
                <span>Known gaps</span>
                <strong>{selected.known_gaps?.length || 0}</strong>
                <p>Unavailable evidence stays visible so a sparse screen cannot masquerade as a calm market.</p>
                <ul>
                  {(selected.known_gaps || []).slice(0, 12).map((gap) => <li key={gap}>{gap}</li>)}
                  {(selected.known_gaps?.length || 0) > 12 && <li>+ {(selected.known_gaps?.length || 0) - 12} more in the instrument register</li>}
                </ul>
              </aside>
            </div>
            <div className="mm-audit-boundary">
              <div>
                <h3>What this desk may (and may not) show</h3>
                <p className="x-under">Atlas caveats, evidence rights</p>
                <p>Restrictions change display rights, not the meaning of zero. A withheld or unavailable value never becomes a calm print.</p>
              </div>
              <div className="mm-audit-boundary__caveats">
                <b>Published atlas caveats</b>
                <ul>
                  {(atlas.caveats || ["No atlas caveat register was supplied."]).map((caveat) => <li key={caveat}>{caveat}</li>)}
                </ul>
              </div>
              <LegalNoticePanel notices={atlasLegalNotices} title="Rights, terms and independence" />
            </div>
          </section>

          <section className="mm-ledger" aria-labelledby="mm-ledger-title">
            <SectionHead
              eyebrow="Markets still to come"
              title="Live, declared and next"
              note="A roadmap row is not presented as data coverage."
              titleId="mm-ledger-title"
            />
            <div className="mm-ledger__summary">
              <div><span>Declared</span><strong>{atlas.coverage?.declared_markets ?? atlas.markets.length}</strong></div>
              <div><span>Live benchmarks</span><strong>{atlas.coverage?.live_benchmarks ?? atlas.markets.filter((market) => market.benchmark).length}</strong></div>
              <div><span>Derived context</span><strong>{atlas.coverage?.derived_context_benchmarks ?? atlas.markets.filter((market) => market.derived_benchmark).length}</strong></div>
              <div><span>Discovery universe</span><strong>{atlas.coverage?.global_discovery_universe ?? atlas.markets.length + (atlas.expansion_ledger?.length || 0)}</strong></div>
            </div>
            <div className="mm-table-wrap">
              <table className="mm-table mm-table--ledger">
                <caption>Current declared market packs</caption>
                <thead><tr><th scope="col">Market</th><th scope="col">Region</th><th scope="col">Benchmark</th><th scope="col">Public coverage</th><th scope="col">State</th></tr></thead>
                <tbody>
                  {atlas.markets.map((market) => (
                    <tr key={market.market_id}>
                      <th scope="row"><b>{market.currency} · {market.display_name}</b><span>{market.market_id}</span></th>
                      <td>{market.region}</td>
                      <td>
                        {market.benchmark?.label
                          || (market.derived_benchmark ? market.derived_benchmark.label + " · derived only" : "declared gap")}
                      </td>
                      <td>
                        {fmt(market.coverage.coverage_pct, "%")}
                        <span>
                          {market.coverage.public_available ?? 0}/{market.coverage.declared_instruments ?? market.metrics.length} public
                          {(market.coverage.derived_context || 0) > 0 ? " · " + market.coverage.derived_context + " derived" : ""}
                        </span>
                      </td>
                      <td><StatusPill value={market.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {(atlas.expansion_ledger?.length || 0) > 0 ? (
              <div className="mm-expansion">
                <div className="mm-expansion__control">
                  <label>
                    <span>Search the source-audited queue</span>
                    <input
                      type="search"
                      value={expansionQuery}
                      onChange={(event) => setExpansionQuery(event.target.value)}
                      placeholder="Country, currency, benchmark, authority or access state"
                    />
                  </label>
                  <p>
                    Showing {visibleExpansion.length} of {atlas.expansion_ledger?.length || 0} candidates · {expansionVerificationLabel}.
                    These are source records, not live quotes.
                  </p>
                </div>
                <div className="mm-table-wrap">
                  <table className="mm-table mm-table--ledger mm-table--expansion">
                    <caption>Global expansion queue: official-source metadata only</caption>
                    <thead><tr><th scope="col">Market</th><th scope="col">Region</th><th scope="col">Candidate benchmark</th><th scope="col">Official source</th><th scope="col">Rights / integration limit</th><th scope="col">Stage</th></tr></thead>
                    <tbody>
                      {visibleExpansion.map((row, index) => {
                        return (
                          <tr key={row.market_id || String(index)}>
                            <th scope="row">
                              <b>{row.currency || "Unavailable"} · {row.market || row.market_id || "planned market"}</b>
                              <span>{row.market_id || "not assigned"}</span>
                            </th>
                            <td>{row.region || "Unavailable"}</td>
                            <td>
                              <b>{row.benchmark || "to validate"}</b>
                              <span>{row.benchmark_kind || "benchmark taxonomy pending"}</span>
                            </td>
                            <td>
                              {row.authority || "to validate"}
                              <span>{row.access?.replaceAll("_", " ").toLowerCase() || "access review pending"}</span>
                            </td>
                            <td>{row.access_note || "Methodology, endpoint and rights review pending."}</td>
                            <td>
                              <StatusPill value={row.status || "planned"} />
                              <span>{row.confidence ? row.confidence.toLowerCase() + " source confidence" : "confidence pending"}</span>
                            </td>
                          </tr>
                        );
                      })}
                      {visibleExpansion.length === 0 && (
                        <tr><td colSpan={6}>No expansion record matches this search.</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <div className="mm-ledger-gap">Expansion ledger unavailable in the degraded USD fallback.</div>
            )}
          </section>

          <details className="mm-disclosure mm-disclosure--method">
            <summary>Methodology, formulas and limits</summary>
            <div className="mm-method-grid">
              {methodologyEntries.map(([key, value]) => (
                <div key={key}><b>{key.replaceAll("_", " ")}</b><p>{prose(value) || String(value)}</p></div>
              ))}
            </div>
          </details>
          </>}
        </>
      )}
    </div>
  );
}
