/** Ligne 0: invented stations and the network's colour code. */
export const STATIONS = [
  'Croix-Noire', 'Porte-Dormante', 'Fosse-aux-Innocents', 'Val-Sans-Retour', 'Quai-des-Absents', 'Saint-Oubli', 'Derniers-Pas', 'Fontaine-Rouge',
  'Quatre-Veuves', 'Place-de-la-Cendre', 'Mire-Loup', 'Pont-aux-Murmures', 'Abbaye-Basse', 'Chemin-Perdu', 'Hôpital-des-Fous', 'Grande-Fosse',
  'Notre-Dame-des-Caves', 'Barrière-du-Soufre', 'Malenuit', 'Carrefour-des-Pendus', 'Fond-de-Seine', 'Les Ossements', 'Porte-d’Ivoire', 'Dernier-Souffle',
];
export const station = (wave: number) => wave < 1 ? STATIONS[0] : STATIONS[wave - 1] ?? (wave === STATIONS.length + 1 ? 'Au-delà' : `Au-delà +${wave - STATIONS.length - 1}`);
export const isInterchange = (wave: number) => wave > 0 && wave % 5 === 0;

export interface LineColour { bg: string; fg: string; }
/** Combo tiers climb the network's colours: cool lines first, hot lines last, gold beyond. */
const TIERS: LineColour[] = [
  { bg: '#d9d6c8', fg: '#12151b' }, { bg: '#7cbf9c', fg: '#0b1a14' }, { bg: '#3f8fd2', fg: '#ffffff' }, { bg: '#a78bd0', fg: '#140d20' }, { bg: '#e488ab', fg: '#220a14' },
  { bg: '#ee8a2c', fg: '#1d0e00' }, { bg: '#ee8a2c', fg: '#1d0e00' }, { bg: '#d93a2b', fg: '#ffffff' }, { bg: '#d93a2b', fg: '#ffffff' }, { bg: '#f2c230', fg: '#17120a' }, { bg: '#17120a', fg: '#f2c230' }, { bg: '#f6f2e4', fg: '#c4281a' },
];
export const tierOf = (mult: number) => (mult >= 20 ? 11 : mult >= 15 ? 10 : Math.max(0, Math.min(9, Math.round(mult) - 1)));
export const comboColour = (mult: number) => TIERS[tierOf(mult)];

import type { PowerupKind, WeaponId } from '../contracts.ts';
export const POWER: Record<PowerupKind, { code: string; fr: string; en: string; c: LineColour }> = {
  instakill: { code: '†', fr: 'Coup unique', en: 'One hit kills', c: { bg: '#d93a2b', fg: '#fff' } },
  double: { code: '×2', fr: 'Double tarif', en: 'Double points', c: { bg: '#f2c230', fg: '#17120a' } },
  maxammo: { code: 'M', fr: 'Munitions', en: 'All weapons refilled', c: { bg: '#3f8fd2', fg: '#fff' } },
  nuke: { code: 'T', fr: 'Évacuation', en: 'Everybody out', c: { bg: '#ee8a2c', fg: '#1d0e00' } },
  medkit: { code: '+', fr: 'Secours', en: 'Full health', c: { bg: '#7cbf9c', fg: '#0b1a14' } },
  rapid: { code: '»', fr: 'Cadence express', en: 'Fast fire, fast reload', c: { bg: '#a78bd0', fg: '#140d20' } },
};
export const WEAPON: Record<WeaponId, { fr: string; key: string }> = {
  pistol: { fr: 'Pistolet', key: '1' }, shotgun: { fr: 'Fusil à pompe', key: '2' }, smg: { fr: 'Pistolet-mitrailleur', key: '3' }, rifle: { fr: 'Fusil d’assaut', key: '4' },
};
/** End-of-run title, by score. */
export const GRADES: [number, string, string][] = [
  [0, 'Passager clandestin', 'Stowaway'], [20000, 'Voyageur', 'Passenger'], [60000, 'Habitué', 'Regular'], [150000, 'Poinçonneur', 'Ticket puncher'],
  [400000, 'Contrôleur', 'Inspector'], [900000, 'Chef de station', 'Stationmaster'], [2500000, 'Dernier conducteur', 'Last driver'],
];
export const grade = (score: number) => GRADES.reduce((a, g) => (score >= g[0] ? g : a));
