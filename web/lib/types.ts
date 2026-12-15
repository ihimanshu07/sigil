/** Shapes returned by the Sigil API. Mirrors api/app/schemas/card.py. */

export const STAT_CODES = ['DRV', 'GUN', 'STL', 'HST', 'RPT', 'CHA'] as const;
export type StatCode = (typeof STAT_CODES)[number];

export interface SubMetric {
  key: string;
  label: string;
  raw: number;
  display: string;
  percentile: number;
  percentile_display: string;
  weight: number;
  description: string;
  unit?: string;
}

export interface StatDetail {
  code: string;
  score: number;
  sub_metrics: SubMetric[];
  explanation: string;
  penalty: number;
  penalty_reasons: string[];
  notes: string[];
}

export interface Profile {
  login: string;
  name: string | null;
  bio: string | null;
  avatar_url: string | null;
  company: string | null;
  location: string | null;
  country: string | null;
  country_name: string | null;
  organization: string | null;
  top_language: string | null;
  followers: number;
  following: number;
  public_repos: number;
  player_number: number;
  github_created_at: string | null;
  github_url: string;
}

export interface Card {
  profile: Profile;
  rating: number;
  tier: string;
  tier_stars: number;
  tier_blurb: string;
  archetype: string;
  archetype_slug: string;
  archetype_blurb: string;
  stats: Record<string, number>;
  stat_details: Record<string, StatDetail>;
  percentiles: Record<string, number | null>;
  population_percentiles: {
    population?: number;
    rating?: number | null;
    stats?: Record<string, number | null>;
    note?: string | null;
  };
  penalties: Record<string, { points?: number; reasons?: string[] } | Record<string, unknown>>;
  languages: { top?: string | null; share?: Record<string, number>; significant?: string[]; count?: number };
  weights: Record<string, number>;
  raw_metrics: Record<string, unknown>;
  record: { wins?: number; losses?: number; draws?: number; played?: number };
  rank: { position?: number; total?: number };
  engine_version: string;
  computed_at: string;
  from_cache: boolean;
  refreshing: boolean;
  card_image_url: string;
  badge_url: string;
  share_url: string;
}

export interface TrendPoint {
  computed_at: string;
  iso_year: number;
  iso_week: number;
  rating: number;
  stats: Record<string, number>;
}

export interface History {
  login: string;
  weeks: number;
  points: TrendPoint[];
  rating_change: number;
  stat_changes: Record<string, number>;
}

export interface Award {
  slug: string;
  name: string;
  description: string;
  hint: string;
  icon: string;
  tier: string;
  category: string;
  target: number;
  progress: number;
  progress_ratio: number;
  unlocked: boolean;
  unlocked_at: string | null;
}

export interface AwardsResponse {
  login: string;
  unlocked_count: number;
  total_count: number;
  awards: Award[];
}

export interface Sector {
  sector: number;
  stat: string;
  name: string;
  tagline: string;
  a: number;
  b: number;
  winner: 'a' | 'b' | 'tie';
  delta: number;
}

export interface VersusResult {
  a: Card;
  b: Card;
  sectors: Sector[];
  sectors_a: number;
  sectors_b: number;
  sectors_drawn: number;
  winner: string | null;
  decided_by: string;
  clean_sweep: boolean;
  margin: number;
  match_id: string | null;
  room_code: string | null;
  share_url: string;
  result_image_url: string;
}

export interface GarageItem {
  id: string;
  login: string;
  kind: 'card' | 'rival';
  theme: string;
  note: string | null;
  rating_at_save: number | null;
  rating_now: number | null;
  rating_change: number | null;
  tier: string | null;
  avatar_url: string | null;
  saved_at: string;
  card_image_url: string;
}

export interface LeagueEntry {
  position: number;
  login: string;
  avatar_url: string | null;
  points: number;
  rating_points: number;
  versus_points: number;
  rating_start: number | null;
  rating_now: number | null;
  rating_delta: number;
  versus_wins: number;
  versus_losses: number;
  country: string | null;
  country_name: string | null;
  organization: string | null;
  language: string | null;
}

export interface Season {
  slug: string;
  label: string;
  iso_year: number;
  iso_week: number;
  starts_on: string;
  ends_on: string;
  is_active: boolean;
  closed_at: string | null;
}

export interface LeagueResponse {
  season: Season;
  scope: string;
  value: string | null;
  entries: LeagueEntry[];
  groups: { value: string; members: number; top_points: number }[];
  total: number;
  scoring: Record<string, unknown>;
}

export interface ThemePalette {
  bg: string;
  panel: string;
  panelAlt: string;
  border: string;
  borderInner: string;
  accent: string;
  accentSoft: string;
  accentWarm: string;
  sun: string;
  deep: string;
  text: string;
  textMuted: string;
  statLabel: string;
  statValue: string;
  starOn: string;
  starOff: string;
}

export interface Theme {
  slug: string;
  name: string;
  description: string;
  order: number;
  unlock: { type: string; threshold?: number; label: string };
  unlocked: boolean;
  progress: number | null;
  palette: ThemePalette;
  gradients: { sky?: string[]; body?: string[]; rim?: string[] };
  fonts: { display: string; displayWeight: number; body: string; bodyWeight: number; numerals: string };
  labels: { rating: string; number: string; crewSuffix: string; watermark: string; brand: string };
  texture: { type: string; opacity: number; spacing: number };
  portrait: {
    filter: string;
    duotoneDark: string;
    duotoneLight: string;
    rim: string;
    rimGlow: number;
    sun: boolean;
    palms: boolean;
  };
  card: {
    cornerChamfer: number;
    topArch: number;
    pointDepth: number;
    borderWidth: number;
    innerLineWidth: number;
  };
}

export interface Methodology {
  engine_version: string;
  scale: { min: number; max: number };
  overall: { formula: string; weights: Record<string, number>; configurable: boolean; note: string };
  normalisation: Record<string, string>;
  stats: {
    code: string;
    name: string;
    tagline: string;
    description: string;
    measures: string[];
    sub_metric_weights: Record<string, number>;
    stat_weight: number;
  }[];
  tiers: { stars: number; name: string; min_rating: number; max_rating: number; blurb: string }[];
  anti_gaming: { rule: string; detail: string }[];
  data_sources: { source: string; used_for: string }[];
  limits: string[];
  faq: { question: string; answer: string }[];
}

export interface SiteStats {
  cards_rated: number;
  population: number;
  mean_rating: number;
  mean_stats: Record<string, number>;
  sectors: number;
}

export interface ApiError {
  error: { code: string; message: string; context?: Record<string, unknown> };
}
