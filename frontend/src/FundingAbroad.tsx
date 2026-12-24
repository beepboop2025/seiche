import { useDesk } from "./desk/deskApi";
import { finite, rows, type Row } from "./desk/deskModel";
import { dayText } from "./fundingDays";

const money = new Intl.DisplayNames(["en"], { type: "currency" });

/** The gap to the rate the source compares this market with, under that rate's own name, and its day when that is another day. */
function against(market: Row): string {
  const { value_bp: gap, asof } = market.spread_to_policy ?? {}, rate = market.policy_anchor?.label;
  if (market.policy_regime === "exchange_rate_targeting") return "Its central bank steers the exchange rate, not an interest rate";
  if (!finite(gap) || typeof asof !== "string" || typeof rate !== "string") return "No official rate to compare it with";
  const size = `${+Math.abs(gap).toFixed(1)} bp ${gap > 0 ? "above" : "below"}`;
  return `${gap === 0 ? "Level with" : size} the ${rate}${asof === market.overnight.asof ? "" : ` on ${dayText(asof)}`}`;
}

/** Overnight rates outside the dollar. The places are kept while the answer is on its way, so nothing below moves. */
export default function FundingAbroad() {
  const { data, error } = useDesk("/api/v2/rates/funding-conditions");
  const markets = rows(data?.markets).filter((market) => market.market_id !== "US-USD");
  const shown = markets.filter((market) => finite(market.overnight?.value)), absent = markets.filter((market) => !shown.includes(market));
  return <section className="fc-abroad" aria-labelledby="funding-abroad-title" aria-busy={!data && !error}>
    <div className="rw-section-title"><h2 id="funding-abroad-title">Overnight cash in other currencies</h2><p>Each market beside a rate its own central bank sets. Levels in different currencies are not ranked. <a href="#today">Open the rates desk</a></p></div>
    {error ? <p role="status">These rates did not load just now. The rates desk lists each market with its source.</p> : <>
      <ul>{data ? shown.map((market) => <li key={market.market_id}><b>{money.of(market.currency) ?? market.currency}</b><strong>{market.overnight.value}%</strong>
        <span>{market.overnight.label}, {dayText(market.overnight.asof)}</span><span>{against(market)}</span></li>)
        : Array.from({ length: 8 }, (_, place) => <li key={place} aria-hidden="true"><b>&nbsp;</b><strong>&nbsp;</strong><span>&nbsp;</span><span>&nbsp;</span></li>)}</ul>
      <p className="fc-absent">{absent.map((market) => <span key={market.market_id}>{money.of(market.currency) ?? market.currency}: not shown. {market.known_gaps?.[0] ?? "No overnight rate is on file."} </span>)}</p></>}
  </section>;
}
