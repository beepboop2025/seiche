import { tabLabel, type TerminalTab } from "./productRoutes";

/** What a working screen holds, in one sentence. A screen with a headline of its own is not listed here. */
const HOLDS: Partial<Record<TerminalTab, string>> = {
  BOARD: "Rates, reserves and positioning in one view, from what markets price down to the cash underneath.",
  GLOBAL: "The dollar outside the United States, the rupee beside it, and the world's other money markets.",
  "FX×MATERIALS": "Currencies, energy and metals where they meet the price of cash.",
  "OIL×FUNDING": "How an oil move can reach the money market, and how dear cash reaches oil.",
  SCARCITY: "How near bank reserves are to the level where overnight cash turns dear.",
  SUPPLY: "What the Treasury settles and what matures, date by date, and how each auction was taken.",
  FORECAST: "Dated odds for funding events, each beside the record such odds have earned.",
  PHYSICS: "The same public data read as a moving system: its resting level, its rhythms and its extremes.",
  HELM: "A paper book that follows the board's own readings. No money stands behind it.",
  MARKET: "Funding beside what other markets price, and what our sister products publish.",
  CALENDAR: "The dates that move cash over the next weeks: settlements, tax days and quarter ends.",
  POSITIONING: "Who holds leveraged Treasury positions, how crowded they are, and what dealers carry.",
  RESONANCE: "Whether the same calendar dates move overnight rates more than they used to.",
  "TIME MACHINE": "Choose a date and rebuild the board from observations dated on or before it.",
  PROOF: "What the historical diagnostic can show, and a sealed ledger you can check yourself.",
  REFEREE: "Three well-known claims about global liquidity, tested on data anyone can check.",
  ACCOUNT: "The research needs no account. Signing in is for alerts by e-mail.",
};

export default function ScreenHead({ tab }: { tab: TerminalTab }) {
  const holds = HOLDS[tab];
  return holds ? <header className="screen-head"><h1>{tabLabel(tab)}</h1><p className="x-under">{holds}</p></header> : null;
}
