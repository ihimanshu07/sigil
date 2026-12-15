/**
 * Typed client for the Sigil API.
 *
 * Two base URLs exist on purpose: the browser talks to the public origin, while
 * server components inside Docker talk to the API over the container network.
 * `apiBase()` picks the right one, so the same function works in both places.
 */

import type {
  AwardsResponse,
  Card,
  History,
  LeagueResponse,
  Methodology,
  SiteStats,
  Theme,
  VersusResult,
} from './types';

export const PUBLIC_API_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, '') ?? 'http://localhost:8000';

const INTERNAL_API_URL = process.env.INTERNAL_API_URL?.replace(/\/$/, '') ?? PUBLIC_API_URL;

export function apiBase(): string {
  return typeof window === 'undefined' ? INTERNAL_API_URL : PUBLIC_API_URL;
}

export class SigilApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly context: Record<string, unknown>;

  constructor(code: string, message: string, status: number, context: Record<string, unknown> = {}) {
    super(message);
    this.name = 'SigilApiError';
    this.code = code;
    this.status = status;
    this.context = context;
  }

  /** True when retrying later is likely to help. */
  get isTransient(): boolean {
    return (
      this.status >= 500 ||
      this.code === 'github_unavailable' ||
      this.code === 'github_rate_limited' ||
      this.code === 'rate_limited'
    );
  }
}

interface FetchOptions extends RequestInit {
  /** Seconds. 0 disables Next's data cache for this call. */
  revalidate?: number;
}

export async function apiFetch<T>(path: string, options: FetchOptions = {}): Promise<T> {
  const { revalidate, ...init } = options;
  const url = `${apiBase()}${path}`;

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      credentials: 'include',
      headers: { Accept: 'application/json', ...(init.headers ?? {}) },
      ...(revalidate === undefined
        ? { cache: 'no-store' as RequestCache }
        : revalidate === 0
          ? { cache: 'no-store' as RequestCache }
          : { next: { revalidate } }),
    });
  } catch (cause) {
    throw new SigilApiError(
      'network_error',
      'Could not reach the Sigil API. Check your connection and try again.',
      0,
      { cause: String(cause) },
    );
  }

  if (response.status === 204) return undefined as T;

  let body: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null;
    }
  }

  if (!response.ok) {
    const envelope = body as { error?: { code?: string; message?: string; context?: Record<string, unknown> } } | null;
    throw new SigilApiError(
      envelope?.error?.code ?? 'http_error',
      envelope?.error?.message ?? `The API returned ${response.status}.`,
      response.status,
      envelope?.error?.context ?? {},
    );
  }

  return body as T;
}

// --- Cards -----------------------------------------------------------------

export const scout = (login: string, opts: { force?: boolean; theme?: string } = {}) => {
  const params = new URLSearchParams();
  if (opts.force) params.set('force', 'true');
  if (opts.theme) params.set('theme', opts.theme);
  const qs = params.toString();
  return apiFetch<Card>(`/api/v1/scout/${encodeURIComponent(login)}${qs ? `?${qs}` : ''}`);
};

export const getCard = (login: string, theme?: string) =>
  apiFetch<Card>(
    `/api/v1/cards/${encodeURIComponent(login)}${theme ? `?theme=${encodeURIComponent(theme)}` : ''}`,
    { revalidate: 300 },
  );

export const getHistory = (login: string, weeks = 12) =>
  apiFetch<History>(`/api/v1/cards/${encodeURIComponent(login)}/history?weeks=${weeks}`, {
    revalidate: 300,
  });

export const deleteCard = (login: string) =>
  apiFetch<{ deleted: boolean }>(`/api/v1/cards/${encodeURIComponent(login)}`, { method: 'DELETE' });

// --- Versus ----------------------------------------------------------------

export const getVersus = (a: string, b: string, theme?: string) =>
  apiFetch<VersusResult>(
    `/api/v1/versus/${encodeURIComponent(a)}/${encodeURIComponent(b)}${
      theme ? `?theme=${encodeURIComponent(theme)}` : ''
    }`,
  );

export const startVersus = (a: string, b: string, live = false) =>
  apiFetch<VersusResult>('/api/v1/versus', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ a, b, live }),
  });

// --- Awards, themes, league, meta -------------------------------------------

export const getAwards = (login: string) =>
  apiFetch<AwardsResponse>(`/api/v1/awards/${encodeURIComponent(login)}`, { revalidate: 300 });

export const getThemes = (rating = 0, versusWins = 0) =>
  apiFetch<Theme[]>(`/api/v1/themes?rating=${rating}&versus_wins=${versusWins}`, {
    revalidate: 3600,
  });

export const getLeague = (
  params: { scope?: string; value?: string; season?: string; limit?: number; offset?: number } = {},
) => {
  const qs = new URLSearchParams();
  if (params.scope) qs.set('scope', params.scope);
  if (params.value) qs.set('value', params.value);
  if (params.season) qs.set('season', params.season);
  if (params.limit) qs.set('limit', String(params.limit));
  if (params.offset) qs.set('offset', String(params.offset));
  return apiFetch<LeagueResponse>(`/api/v1/league?${qs.toString()}`, { revalidate: 60 });
};

export const getSeasons = () =>
  apiFetch<{ seasons: import('./types').Season[]; active: import('./types').Season | null }>(
    '/api/v1/league/seasons',
    { revalidate: 300 },
  );

export const getMethodology = () =>
  apiFetch<Methodology>('/api/v1/methodology', { revalidate: 3600 });

export const getStats = () => apiFetch<SiteStats>('/api/v1/stats', { revalidate: 30 });

export const getSamples = (limit = 10) =>
  apiFetch<{ samples: Card[]; count: number }>(`/api/v1/samples?limit=${limit}`, {
    revalidate: 300,
  });

// --- Garage & auth ----------------------------------------------------------

export const getGarage = () =>
  apiFetch<{ cards: import('./types').GarageItem[]; rivals: import('./types').GarageItem[] }>(
    '/api/v1/garage',
  );

export const saveToGarage = (login: string, kind: 'card' | 'rival' = 'card', theme?: string) =>
  apiFetch<{ saved: boolean; created: boolean }>('/api/v1/garage', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ login, kind, theme }),
  });

export const removeFromGarage = (id: string) =>
  apiFetch<{ removed: boolean }>(`/api/v1/garage?id=${encodeURIComponent(id)}`, {
    method: 'DELETE',
  });

export const refreshGarageItem = (id: string) =>
  apiFetch<{ refreshed: boolean }>(`/api/v1/garage/${encodeURIComponent(id)}/refresh`, {
    method: 'POST',
  });

export const getMe = () =>
  apiFetch<{ authenticated: boolean; user: { login: string; name: string | null; avatar_url: string | null; include_private: boolean } | null }>(
    '/api/v1/auth/me',
  );

export const logout = () => apiFetch<{ signed_out: boolean }>('/api/v1/auth/logout', { method: 'POST' });

export const signInUrl = (next = '/garage', includePrivate = false) =>
  `${PUBLIC_API_URL}/api/v1/auth/github?next=${encodeURIComponent(next)}${
    includePrivate ? '&include_private=true' : ''
  }`;

// --- Live rooms --------------------------------------------------------------

/** WebSocket URL for a live race room, derived from the public API origin. */
export function liveRoomUrl(roomCode: string): string {
  const base = PUBLIC_API_URL.replace(/^http/, 'ws');
  return `${base}/api/v1/versus/live/${encodeURIComponent(roomCode)}`;
}

// --- Account & API keys ------------------------------------------------------

export const deleteAccount = () =>
  apiFetch<{ deleted: boolean; message: string }>('/api/v1/auth/me', { method: 'DELETE' });

export interface ApiKey {
  id: string;
  name: string;
  prefix: string;
  rate_limit_per_hour: number;
  request_count: number;
  last_used_at: string | null;
  created_at: string;
  is_active: boolean;
}

export const listApiKeys = () =>
  apiFetch<{ keys: ApiKey[]; default_rate_limit_per_hour: number }>('/api/v1/keys');

export const createApiKey = (name: string) =>
  apiFetch<{
    id: string;
    name: string;
    prefix: string;
    key: string;
    rate_limit_per_hour: number;
    warning: string;
  }>('/api/v1/keys', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });

export const revokeApiKey = (id: string) =>
  apiFetch<{ revoked: boolean }>(`/api/v1/keys/${encodeURIComponent(id)}`, { method: 'DELETE' });
