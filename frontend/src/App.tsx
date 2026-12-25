import { createElement, useEffect, useRef, useState, lazy, Suspense, type CSSProperties } from "react";
import { flushSync } from "react-dom";
import { API_BASE } from "./apiBase";
import { authHeaders } from "./auth";
import { BoardWithheldError, refreshBoardSources } from "./boardRequest";
import { announceBoard } from "./boardFeed";
import { apiCheckStatus } from "./snapshotStatus";
import { Any } from "./lib";
import { AppSkeleton, TabSkeleton } from "./Skeleton";
import type { Command } from "./commands";
import { useDepth, DepthDial } from "./depth";
import { useAttentionMarks } from "./attention";
import { MotionProvider, MotionToggle } from "./motion/motionMode";
import { tabSharePath } from "./shareRoutes";
import ScreenHead from "./ScreenHead";
import { TERMINAL_TABS as TABS, terminalTabFromHash, type TerminalTab as Tab } from "./productRoutes";

const CommandPalette = lazy(() => import("./CommandPalette"));

const COMPACT_DEVICE_QUERY = "(max-width: 800px), (pointer: coarse)";
const BOARD_REFRESH_MS = 60_000;

const runWhenIdle = (task: () => void, timeout: number): (() => void) => {
  const requestIdle = window.requestIdleCallback?.bind(window);
  if (typeof requestIdle === "function") {
    const idleId = requestIdle(task, { timeout });
    return () => window.cancelIdleCallback(idleId);
  }
  const timer = globalThis.setTimeout(task, Math.min(timeout, 1200));
  return () => globalThis.clearTimeout(timer);
};

// Tabs are code-split: only the one you open ships its JS. This keeps the
// first paint small and fast; each chunk streams in behind a skeleton.
const Dispatches = lazy(() => import("./tabs/Dispatches"));
const Today = lazy(() => import("./tabs/Today"));
const RatesDesk = lazy(() => import("./desk/RatesDesk"));
const SourceClocks = lazy(() => import("./desk/SourceClocks"));
const Board = lazy(() => import("./tabs/Board"));
const MoneyMarkets = lazy(() => import("./tabs/MoneyMarkets"));
const MarketWorkbench = lazy(() => import("./tabs/MarketWorkbench"));
const Geography = lazy(() => import("./tabs/Geography"));
const GiftCity = lazy(() => import("./tabs/GiftCity"));
const Corpus = lazy(() => import("./tabs/Corpus"));
const Research = lazy(() => import("./tabs/Research"));
const Forecast = lazy(() => import("./tabs/Forecast"));
const Physics = lazy(() => import("./tabs/Physics"));
const Helm = lazy(() => import("./tabs/Helm"));
const Market = lazy(() => import("./tabs/Market"));
const Global = lazy(() => import("./tabs/Global"));
const Estuary = lazy(() => import("./tabs/Estuary"));
const OilFunding = lazy(() => import("./tabs/OilFunding"));
const Calendar = lazy(() => import("./tabs/Calendar"));
const Scarcity = lazy(() => import("./tabs/Scarcity"));
const Supply = lazy(() => import("./tabs/Supply"));
const Positioning = lazy(() => import("./tabs/Positioning"));
const Resonance = lazy(() => import("./tabs/Resonance"));
const TimeMachine = lazy(() => import("./tabs/TimeMachine"));
const Proof = lazy(() => import("./tabs/Proof"));
const Referee = lazy(() => import("./tabs/Referee"));
const System = lazy(() => import("./tabs/System"));
const Account = lazy(() => import("./tabs/Account"));

// TODAY leads with the argument, its evidence and its countercase. The full
// terminal remains one click away in BOARD, but a reader no longer has to
// reverse-engineer the desk's view from seventeen instruments before learning
// what matters. Hash routing stays authoritative, so every existing deep link
// continues to resolve by name.
// DISPATCHES sits second because the frozen letters are the public record of
// what the desk said before outcomes arrived.
// MONEY MARKETS follows the core board as the native-frequency global cash
// desk. CORPUS is promoted beside it as the drill-down from registered lake to
// exact canonical observation. GLOBAL, FX×MATERIALS and OIL×FUNDING then carry offshore-dollar
// coupling, the physical-cash transmission channel and the barrel's
// bidirectional funding loop as context surfaces, never hidden composite
// inputs. SCARCITY and SUPPLY carry the two forward-looking Fed plumbing views.
// Digit shortcuts index TABS positionally; hash routes remain name-based.
// The public product entry owns the bare URL. Named desk routes retain their
// existing tab and sub-route identities, including positional shortcuts.
const DEFAULT_TAB: Tab = "MONEY MARKETS";

const hashToTab = (): Tab => terminalTabFromHash(window.location.hash) ?? DEFAULT_TAB;

export default function App() {
  return (
    <MotionProvider>
      <AppInner />
    </MotionProvider>
  );
}

function AppInner() {
  const [snap, setSnap] = useState<Any | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [withheld, setWithheld] = useState(false);
  const [live, setLive] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [checkedAt, setCheckedAt] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>(hashToTab());
  const [palette, setPalette] = useState(false);
  const [help, setHelp] = useState(false);
  useEffect(() => {
    const openCommands = () => setPalette(true);
    const openHelp = () => setHelp(true);
    document.addEventListener("seiche:open-commands", openCommands);
    document.addEventListener("seiche:open-help", openHelp);
    return () => {
      document.removeEventListener("seiche:open-commands", openCommands);
      document.removeEventListener("seiche:open-help", openHelp);
    };
  }, []);
  const [compactDevice] = useState(() => window.matchMedia(COMPACT_DEVICE_QUERY).matches);
  const { setDepth, stepDepth } = useDepth();

  // unseen-panel marks re-arm on every tab visit
  useAttentionMarks(tab);

  // Sharing is useful after the board is readable, not while it is becoming
  // readable. Keep its canvas/composition code out of the entry bundle and
  // mount the card observer only after the browser has an idle window.
  useEffect(() => {
    let disposed = false;
    let unmount: (() => void) | undefined;
    let cancelIdle: () => void = () => undefined;
    const delay = window.setTimeout(() => {
      cancelIdle = runWhenIdle(() => {
        void import("./cardShare").then(({ mountCardShare }) => {
          if (!disposed) unmount = mountCardShare();
        });
      }, 2000);
    }, compactDevice ? 10_000 : 800);
    return () => {
      disposed = true;
      window.clearTimeout(delay);
      cancelIdle();
      unmount?.();
    };
  }, [compactDevice]);

  // Tab switches ride the View Transitions API where it exists: the old view
  // cross-dissolves into the new one on the compositor. Falls back to the
  // plain state change everywhere else.
  const switchTab = (t: Tab) => {
    const doc = document as Any;
    if (doc.startViewTransition && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      const transition = doc.startViewTransition(() => flushSync(() => setTab(t))) as ViewTransition;
      // A newer navigation may legitimately supersede this animation. Chrome
      // rejects ready with AbortError("Transition was skipped") in that case;
      // consuming only that expected rejection keeps it out of the error
      // channel while preserving visibility for real transition failures.
      void transition.ready.catch((reason: unknown) => {
        const skipped = reason instanceof DOMException
          && reason.name === "AbortError"
          && /transition was skipped/i.test(reason.message);
        if (!skipped) console.error("view transition failed before animation readiness", reason);
      });
    } else {
      setTab(t);
    }
  };

  const goTab = (t: Tab, sub?: string) => {
    window.location.hash = sub ? `${t.toLowerCase()}/${sub}` : t.toLowerCase();
    // The hashchange listener below is the single state-transition path.
    // Calling switchTab here too started two overlapping transitions.
  };

  const onCommand = (cmd: Command) => {
    if (cmd.type === "tab") goTab(cmd.tab as Tab);
    else if (cmd.type === "asof") goTab("TIME MACHINE", cmd.date);
    else if (cmd.type === "href") window.location.href = cmd.url;
    else if (cmd.type === "depth") setDepth(cmd.level);
  };

  // The public publisher and live API are independent evidence sources.
  const snapshot = useRef<Any | null>(null);
  const generation = useRef(0);
  const pending = useRef<AbortController | null>(null);
  const apiRestricted = useRef(false);
  const refresh = async (forceApi = false) => {
    if (pending.current) return;
    const epoch = generation.current;
    const controller = new AbortController();
    pending.current = controller;
    try {
      const result = await refreshBoardSources("/data/overview.json", `${API_BASE}/api/overview`, {
        signal: controller.signal, headers: authHeaders(),
        apiEnabled: forceApi || !apiRestricted.current,
        onSnapshot: ({ data, live: liveSource }) => {
          if (epoch !== generation.current || controller.signal.aborted) return;
          // An older CDN generation cannot replace a newer visible snapshot.
          if (snapshot.current && Date.parse(data.generated_at) < Date.parse(snapshot.current.generated_at)) return;
          snapshot.current = data;
          setSnap(data); setLive(liveSource); setErr(null); setWithheld(false);
          announceBoard("ready", data);
        },
      });
      if (epoch !== generation.current || controller.signal.aborted) return;
      apiRestricted.current = result.apiRestricted;
      setRefreshError(result.refreshError);
      if (result.apiChecked) setCheckedAt(new Date().toISOString());
    } catch (reason) {
      if (epoch !== generation.current || controller.signal.aborted) return;
      if (reason instanceof BoardWithheldError) {
        // The publication withdrew the board: never keep showing earlier values.
        apiRestricted.current = true;
        snapshot.current = null;
        setSnap(null); setLive(false); setRefreshError(null);
        setWithheld(true); setErr(reason.message);
        announceBoard("withheld");
        return;
      }
      const message = reason instanceof Error ? reason.message : "The source could not be refreshed.";
      if (snapshot.current) setRefreshError(message); else { setErr(message); announceBoard("failed"); }
    } finally {
      if (pending.current === controller) pending.current = null;
    }
  };
  const retry = () => { setErr(null); setRefreshError(null); void refresh(true); };
  useEffect(() => {
    void refresh();
    const whenVisible = () => { if (document.visibilityState === "visible") void refresh(); };
    const timer = setInterval(whenVisible, BOARD_REFRESH_MS);
    const onHash = () => { const next = terminalTabFromHash(window.location.hash); if (next || !window.location.hash) switchTab(next ?? DEFAULT_TAB); };
    window.addEventListener("hashchange", onHash);
    document.addEventListener("visibilitychange", whenVisible);
    return () => {
      ++generation.current;
      clearInterval(timer);
      pending.current?.abort(); pending.current = null;
      window.removeEventListener("hashchange", onHash);
      document.removeEventListener("visibilitychange", whenVisible);
    };
  }, []);

  // Momentum scroll: Lenis wraps native scroll (sticky, anchors and a11y keep
  // working) and gives the page its water weight. Native scrolling is faster
  // and more predictable on compact/coarse-pointer devices; desktop loads the
  // enhancement after the core terminal has yielded once.
  useEffect(() => {
    if (compactDevice || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let disposed = false;
    let stop: (() => void) | undefined;
    const cancelIdle = runWhenIdle(() => {
      void import("lenis").then(({ default: Lenis }) => {
        if (disposed) return;
        const lenis = new Lenis({ lerp: 0.12, wheelMultiplier: 0.9 });
        let raf = 0;
        const loop = (time: number) => { lenis.raf(time); raf = requestAnimationFrame(loop); };
        raf = requestAnimationFrame(loop);
        stop = () => { cancelAnimationFrame(raf); lenis.destroy(); };
      });
    }, 1800);
    return () => {
      disposed = true;
      cancelIdle();
      stop?.();
    };
  }, [compactDevice]);

  // The command line: ⌘K / Ctrl+K anywhere. `/` outside inputs finds a page, as on every other page. Ctrl+1..9 tabs,
  // `[` / `]` step the sounding shallower / deeper, `?` the shortcut overlay.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      const typing = el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.isContentEditable;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((p) => !p);
      } else if (e.key === "/" && !typing) {
        e.preventDefault();
        document.dispatchEvent(new Event("seiche:open-find"));
      } else if (e.key === "?" && !typing) {
        e.preventDefault();
        setHelp((h) => !h);
      } else if (e.key === "Escape") {
        setHelp(false);
      } else if ((e.key === "[" || e.key === "]") && !typing && !e.ctrlKey && !e.metaKey) {
        stepDepth(e.key === "[" ? -1 : 1);
      } else if ((e.ctrlKey || e.metaKey) && e.key >= "1" && e.key <= "9") {
        const t = TABS[parseInt(e.key, 10) - 1];
        if (t) { e.preventDefault(); window.location.hash = t.toLowerCase(); }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Fully open: the whole terminal renders for everyone, no sign in.
  // Accounts exist only for optional email alerts (ACCOUNT tab).
  // This desk owns its evidence request. Keep its form mounted when the
  // unrelated overview finishes loading or its background refresh changes.
  if (tab === "GEOGRAPHY") {
    return <main className="app research-app" id="main" data-tab={tab} data-share-disabled="true">
      <Suspense fallback={<TabSkeleton />}><Geography /></Suspense></main>;
  }
  if (tab === "GIFT CITY") {
    return <main className="app research-app" id="main" data-tab={tab} data-share-disabled="true">
      <Suspense fallback={<TabSkeleton />}><GiftCity /></Suspense></main>;
  }
  if (tab === "MONEY MARKETS" && (!snap || err)) {
    return <main className="app research-app" id="main" data-tab={tab}>
      <Suspense fallback={<TabSkeleton />}><MoneyMarkets snap={{}} boardWithheld={withheld} /></Suspense></main>;
  }
  if (tab === "WORKBENCH" && (!snap || err)) {
    return <main className="app research-app" id="main" data-tab={tab}>
      <Suspense fallback={<TabSkeleton />}><MarketWorkbench /></Suspense></main>;
  }
  if (tab === "RESEARCH" && (!snap || err)) {
    return <main className="app research-app" id="main" data-tab={tab}>
      <Suspense fallback={<TabSkeleton />}><Research /></Suspense></main>;
  }
  // These tools load their own evidence and do not depend on the funding board.
  if (tab === "CORPUS" || tab === "DISPATCHES" || tab === "ACCOUNT") {
    return <main className="app research-app" id="main" data-tab={tab}>
      <Suspense fallback={<TabSkeleton />}>
        {tab === "CORPUS" ? <Corpus /> : tab === "DISPATCHES" ? <Dispatches /> : <><ScreenHead tab="ACCOUNT" /><Account /></>}
      </Suspense></main>;
  }
  if (!snap && (tab === "TODAY" || tab === "SYSTEM")) {
    return <main className="app research-app" id="main" data-tab={tab}><Suspense fallback={<TabSkeleton/>}>
      {tab === "TODAY" ? <RatesDesk/> : <SourceClocks snapshot={{}}/>}
    </Suspense><p className="sub">The rates desk reads its independent public source records. {err || "The broader funding board is loading."}</p></main>;
  }
  if (err && !snap) {
    return (
      <main className="app research-app" id="main" data-tab={tab}>
        <div className="errbox" data-board-state={withheld ? "withheld" : "error"}>
          <div className="errtitle">{withheld
            ? "The funding board is withheld pending source-rights qualification"
            : "The funding board could not be loaded"}</div>
          <div className="errmsg">{err}</div>
          <div className="erractions">
            <button className="btn-accent" onClick={retry}>{withheld ? "Check again" : "Retry"}</button>
            {withheld && <a href="#money%20markets">Open Money markets</a>}
            <a href="#workbench">Open the research workbench</a>
          </div>
        </div>
        {createElement("economic-context", { "aria-label": "Available economic observations" })}
      </main>
    );
  }
  if (!snap) return <main className="app research-app" id="main" data-tab={tab}><AppSkeleton /></main>;

  const c = snap.engines?.composite ?? {};
  const compositeCoverage = typeof c.coverage_pct === "number" ? c.coverage_pct : null;
  const compositeUnavailable = c.ok === false;
  const compositeFaulted = compositeUnavailable || (c.dead_inputs?.length ?? 0) > 0
    || (compositeCoverage !== null && compositeCoverage < 100);
  const faultImpact = compositeUnavailable
    ? `The composite is unavailable${c.reason ? `: ${c.reason}` : ""}`
    : compositeFaulted
    ? `Composite inputs that use it are degraded or missing${compositeCoverage === null ? ", and its coverage is reduced" : `; the composite covers ${compositeCoverage.toFixed(1)}% of its weights`}`
    : compositeCoverage === null
      ? "Views that depend on it may be degraded"
      : `Views that depend on it may be degraded; the composite still covers ${compositeCoverage.toFixed(1)}% of its weights`;
  const tabCardPath = tabSharePath(tab);

  return (
    <main className="app research-app" id="main" data-tab={tab}>
      {refreshError && <div className="rw-notice" role="status">{refreshError} The dated snapshot remains visible. <button className="rw-button" onClick={retry}>Refresh</button></div>}
      <section className="research-observation-bar" aria-label="Snapshot status">
        <div><span>Funding research</span><strong>{live ? "API snapshot" : "Published snapshot"}</strong></div>
        <div><span>Snapshot assembled</span><strong>{snap.generated_at?.slice(0, 16).replace("T", " ") ?? "Unavailable"} UTC</strong></div>
        <div><span>Refresh status</span><strong>{apiRestricted.current ? "Checking published data every minute" : apiCheckStatus(checkedAt, refreshError)}</strong></div>
        <a href="#system">Inspect source coverage</a>
      </section>

      {help && (
        <div className="kshort-backdrop" onClick={() => setHelp(false)}>
          <div className="kshort" role="dialog" aria-label="keyboard shortcuts" onClick={(e) => e.stopPropagation()}>
            <h2>Keyboard shortcuts</h2>
            <div className="row"><span>command line: function codes (BRD, FCT, SWELL…) or search</span><kbd>⌘K</kbd></div>
            <div className="row"><span>find a page, a market, a currency or an article</span><kbd>/</kbd></div>
            <div className="row"><span>this panel</span><kbd>?</kbd></div>
            <div className="row"><span>sounding shallower / deeper (glance · desk · deep)</span><kbd>[ &nbsp; ]</kbd></div>
            <div className="row"><span>jump to tabs 1 to 9</span><kbd>Ctrl/⌘ 1 to 9</kbd></div>
            <div className="row"><span>replay a date: type it in the command line</span><kbd>ASOF 2019-09-16</kbd></div>
            <div className="row"><span>close</span><kbd>Esc</kbd></div>
            <div className="foot">hash routing is authoritative: any #tab in the URL wins.</div>
          </div>
        </div>
      )}

      {palette && (
        <Suspense fallback={null}>
          <CommandPalette onClose={() => setPalette(false)} onCommand={onCommand} />
        </Suspense>
      )}

      {snap.faults?.length > 0 && tab !== "SYSTEM" && (
        <div className="faults">
          {snap.faults.length === 1 ? "One source has a fault" : `${snap.faults.length} sources have a fault`}: {snap.faults.map((f: Any) => f.source).join(", ")}.{" "}
          {faultImpact}. <a href="#system">See every source and its clock</a>
        </div>
      )}

      <Suspense fallback={<TabSkeleton />}>
        <div
          className="tabview"
          key={tab}
          data-share-path={tabCardPath ?? undefined}
          data-share-disabled={tabCardPath ? undefined : "true"}
        >
          {/* These two open with a headline of their own whenever they have data. */}
          {tab !== "FX×MATERIALS" && tab !== "OIL×FUNDING" && <ScreenHead tab={tab} />}
          {tab === "TODAY" && <Today snap={snap} live={live} />}
          {tab === "BOARD" && <Board snap={snap} live={live} />}
          {tab === "MONEY MARKETS" && <MoneyMarkets snap={snap} />}
          {tab === "WORKBENCH" && <MarketWorkbench />}
          {tab === "RESEARCH" && <Research />}
          {tab === "SCARCITY" && <Scarcity snap={snap} />}
          {tab === "SUPPLY" && <Supply snap={snap} />}
          {tab === "FORECAST" && <Forecast snap={snap} />}
          {tab === "PHYSICS" && <Physics snap={snap} />}
          {tab === "HELM" && <Helm snap={snap} />}
          {tab === "MARKET" && <Market snap={snap} />}
          {tab === "GLOBAL" && <Global snap={snap} />}
          {tab === "FX×MATERIALS" && <Estuary snap={snap} />}
          {tab === "OIL×FUNDING" && <OilFunding snap={snap} />}
          {tab === "CALENDAR" && <Calendar snap={snap} />}
          {tab === "POSITIONING" && <Positioning snap={snap} />}
          {tab === "RESONANCE" && <Resonance snap={snap} />}
          {tab === "TIME MACHINE" && <TimeMachine live={live} />}
          {tab === "PROOF" && <Proof snap={snap} />}
          {tab === "REFEREE" && <Referee snap={snap} />}
          {tab === "SYSTEM" && <System snap={snap} live={live} />}
        </div>
      </Suspense>

      <aside className="network-rail" aria-labelledby="network-rail-title">
        <div className="network-rail__head">
          <span>The stress chain</span>
          <strong id="network-rail-title">Follow the pressure after it leaves the plumbing.</strong>
        </div>
        <div className="network-rail__links">
          <a href="https://liquilens.in/">
            <b>Institutions</b>
            <span>LiquiLens</span>
            <small>See which lender should feel funding stress first.</small>
          </a>
          <a href="https://liquilens-undertow.com/">
            <b>Markets</b>
            <span>Undertow</span>
            <small>See what a position-sized exit could cost.</small>
          </a>
          <a href="https://myquantdoesntspeakenglish.com/">
            <b>Plain English</b>
            <span>My Quant Doesn’t Speak English</span>
            <small>Read every Seiche, LiquiLens and Undertow dispatch together.</small>
          </a>
        </div>
      </aside>

      <aside className="telegram-rail" aria-labelledby="telegram-rail-title">
        <div className="telegram-rail__head">
          <span>The sonar inbox</span>
          <strong id="telegram-rail-title">Choose the alert surface that matches the question.</strong>
          <small>Every destination is opt-in. The website shares no visitor data with Telegram.</small>
        </div>
        <div className="telegram-rail__links">
          <a className="primary" href="https://t.me/LiquidityLabDesk" target="_blank" rel="noopener noreferrer">
            <b>Free daily channel</b><span>@LiquidityLabDesk</span><small>One reviewed read across the whole stress chain.</small>
          </a>
          <a href="https://t.me/seiche_desk_bot?start=site_ecosystem" target="_blank" rel="noopener noreferrer">
            <b>This instrument</b><span>@seiche_desk_bot</span><small>Funding regime, week ahead, sources, and the public record.</small>
          </a>
          <a href="https://t.me/LiquiLens_bot?start=seiche_ecosystem" target="_blank" rel="noopener noreferrer">
            <b>Institutions</b><span>@LiquiLens_bot</span><small>Which lender should feel the pressure first?</small>
          </a>
          <a href="https://t.me/undertow_LiquiLens_bot?start=ref_seiche_ecosystem" target="_blank" rel="noopener noreferrer">
            <b>Market exits</b><span>@undertow_LiquiLens_bot</span><small>What could a position-sized exit cost?</small>
          </a>
        </div>
      </aside>

      <div className="footer">
        SEICHE: a standing wave in an enclosed basin, invisible until it sloshes over the edge. ·
        Not investment advice. The core board uses public APIs with their native lags (COT is T+3 by construction); global coverage labels credentialed, licensed, derived-only and unavailable inputs instead of hiding them. ·
        Composite weights are editorial and live in backend/seiche/config.py.
        <br />
        <a href="mailto:desk@seiche.info" style={{ color: "var(--dim)" }}>desk@seiche.info</a> ·{" "}
        <a href="/guide" style={{ color: "var(--dim)" }}>guide</a> ·{" "}
        <a href="/methodology" style={{ color: "var(--dim)" }}>methodology</a> ·{" "}
        <a href="/ampleness" style={{ color: "var(--dim)" }}>ampleness check</a> ·{" "}
        <a href="/skeptic" style={{ color: "var(--dim)" }}>skeptic pack</a> ·{" "}
        <a href="/developers" style={{ color: "var(--dim)" }}>API + MCP</a> ·{" "}
        <a href="/markets/" style={{ color: "var(--dim)" }}>world markets atlas</a> ·{" "}
        <a href="/datasets/direct-ofr/" style={{ color: "var(--dim)" }}>academic dataset + DCAT</a> ·{" "}
        <a href="/use-cases" style={{ color: "var(--dim)" }}>when to use Seiche</a> ·{" "}
        <a href="/support" style={{ color: "var(--dim)" }}>support</a> ·{" "}
        <a href="https://t.me/seiche_desk_bot" style={{ color: "var(--dim)" }}>@seiche_desk_bot on Telegram</a> ·{" "}
        <a href="https://t.me/LiquidityLabDesk" style={{ color: "var(--dim)" }}>the daily read on Telegram</a> ·{" "}
        <a href="/terms" style={{ color: "var(--faint)" }}>terms</a> ·{" "}
        <a href="/privacy" style={{ color: "var(--faint)" }}>privacy</a>
        <br />
        Part of the <a href="https://liquilens.in" style={{ color: "var(--dim)" }}>LiquiLens ecosystem</a>.
        <br />
        <span className="company-line">Seiche · LIQUILENS PRIVATE LIMITED · registered company in India · DPIIT recognised startup, certificate DIPP290644</span>
        <br />
        From the same lab: <a href="https://liquilens-undertow.com" style={{ color: "var(--dim)" }}>Undertow</a>, the cross-market liquidity terminal: exit cost at your size, tiers across nine segments, and a sealed record that keeps its own misses. Seiche watches the plumbing; Undertow watches whether the market will still be there when you exit. Live on the MARKET tab.
        <br />
        The full editorial wire: <a href="https://myquantdoesntspeakenglish.com/" style={{ color: "var(--dim)" }}>My Quant Doesn’t Speak English</a> consolidates every Seiche, LiquiLens and Undertow dispatch, plus original investigations.
        <br />
        Sibling project: <a href="https://palimpsest.info" style={{ color: "var(--dim)" }}>Palimpsest</a>, which works the opposite problem. Seiche exists because the Fed publishes its plumbing every week; Palimpsest measures what happens when a state stops publishing by watching China's information controls. The China desk under Money markets reads its CNY leg from the ECB USD/CNY reference rate; the Federal Reserve H.10 CNY FX leg, local benchmark rates and a local-rate regime remain withheld pending redistribution permission.
      </div>
    </main>
  );
}
