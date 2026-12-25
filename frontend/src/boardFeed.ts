/**
 * The published board, read once and shown in two places: the front page's clock and the desk below it.
 *
 * App owns the requests (the dated static file first, then the live answer) and every rule about which one may replace
 * the other. It announces each accepted board here, so the front page adds no request and never shows another edition.
 */
import { useSyncExternalStore } from "react";

export type BoardFeed = { state: "loading" | "ready" | "withheld" | "failed"; board: Record<string, any> | null };

let current: BoardFeed = { state: "loading", board: null };
const readers = new Set<() => void>();
const subscribe = (tell: () => void) => { readers.add(tell); return () => { readers.delete(tell); }; };

export function announceBoard(state: BoardFeed["state"], board: Record<string, any> | null = null): void {
  current = { state, board };
  readers.forEach((tell) => tell());
}

export const useBoardFeed = (): BoardFeed => useSyncExternalStore(subscribe, () => current, () => current);
