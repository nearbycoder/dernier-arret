// Local-server leaderboard with a localStorage fallback (hosted build, vite dev, server down). "MAISON" rows are house rivals, never presented as people.
import { LOCAL } from '../assets.ts';
import type { LeaderboardEntry, RunStats } from '../contracts.ts';
export type Board = 'all' | 'day';
export interface BoardEntry extends LeaderboardEntry { house?: boolean }
const KEY = 'da.leaderboard', MAX = 50;
const H = (name: string, score: number, wave: number, kills: number, head: number, mult: number): BoardEntry => ({ name: `MAISON · ${name}`, score, wave, kills, headshots: head, shots: 0, hits: 0, bestCombo: mult, bestMultikill: 0, timeSec: 0, date: '', house: true });
/** scores to chase on an empty board; see docs/GAMEPLAY.md for which skill level reaches which */
export const HOUSE: BoardEntry[] = [H('LE CHEF DE GARE', 2500000, 18, 390, 230, 17), H('LA CONTRÔLEUSE', 1000000, 12, 240, 95, 11), H("L'AIGUILLEUR", 350000, 8, 145, 40, 9), H('LE BALAYEUR', 100000, 5, 66, 13, 6), H('LE FRAUDEUR', 25000, 3, 30, 5, 4)];
const sortTrim = (l: BoardEntry[]) => l.sort((a, b) => b.score - a.score).slice(0, MAX);
const local = (): BoardEntry[] => { try { const v = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(v) ? v.filter(e => e && Number.isFinite(e.score) && typeof e.name === 'string') : []; } catch { return []; } };
const today = () => new Date().toDateString();
async function api(path: string, init?: RequestInit): Promise<any | null> { if (!LOCAL) return null; try { const r = await fetch(path, { ...init, signal: AbortSignal.timeout(2500) }); if (!r.ok || !(r.headers.get('content-type') || '').includes('json')) return null; return await r.json(); } catch { return null; } }
export const cleanName = (s: string) => s.normalize('NFC').replace(/[^\p{L}\p{N} ._'’-]/gu, '').replace(/\s+/g, ' ').trim().slice(0, 16) || 'ANONYME';
let cache: BoardEntry[] = [];
export async function fetchBoard(board: Board = 'all'): Promise<BoardEntry[]> {
  const r = await api(`/api/leaderboard?board=${board}`); let rows: BoardEntry[] = Array.isArray(r?.entries) ? r.entries : local(); if (board === 'day') return sortTrim(rows.filter(e => new Date(e.date).toDateString() === today()));
  rows = sortTrim([...rows, ...HOUSE]); cache = rows; return rows; }
export async function submit(name: string, stats: RunStats): Promise<{ rank: number; board: BoardEntry[] }> {
  const e: BoardEntry = { ...stats, name: cleanName(name), date: new Date().toISOString() }; const r = await api('/api/leaderboard', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(e) });
  if (!r) try { localStorage.setItem(KEY, JSON.stringify(sortTrim([...local(), e]))); } catch { /* private mode */ }
  try { localStorage.setItem('da.name', e.name); } catch { /* ignore */ } const board = await fetchBoard(); const i = board.findIndex(b => !b.house && b.date === e.date && b.score === e.score); return { rank: i < 0 ? rankOf(e.score) : i + 1, board }; }
export const rankOf = (score: number) => 1 + (cache.length ? cache : [...HOUSE]).filter(e => e.score > score).length;
export const lastName = () => { try { return localStorage.getItem('da.name') || ''; } catch { return ''; } };
