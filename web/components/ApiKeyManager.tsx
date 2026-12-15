'use client';

import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';

import {
  createApiKey,
  getMe,
  listApiKeys,
  revokeApiKey,
  signInUrl,
  SigilApiError,
  type ApiKey,
} from '@/lib/api';
import { relativeTime } from '@/lib/format';

export function ApiKeyManager() {
  const pathname = usePathname();
  const [state, setState] = useState<'loading' | 'anon' | 'ready'>('loading');
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [limit, setLimit] = useState(0);
  const [name, setName] = useState('');
  const [secret, setSecret] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getMe()
      .then(async (me) => {
        if (!me.authenticated) {
          setState('anon');
          return;
        }
        const data = await listApiKeys();
        setKeys(data.keys);
        setLimit(data.default_rate_limit_per_hour);
        setState('ready');
      })
      .catch(() => setState('anon'));
  }, []);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setMessage(null);
    try {
      const created = await createApiKey(name.trim());
      setSecret(created.key);
      setName('');
      const data = await listApiKeys();
      setKeys(data.keys);
    } catch (error) {
      setMessage(error instanceof SigilApiError ? error.message : 'The key was not created.');
    } finally {
      setBusy(false);
    }
  }

  async function revoke(key: ApiKey) {
    setBusy(true);
    try {
      await revokeApiKey(key.id);
      setKeys((list) => list.map((k) => (k.id === key.id ? { ...k, is_active: false } : k)));
      setMessage(`Revoked “${key.name}”.`);
    } catch (error) {
      setMessage(error instanceof SigilApiError ? error.message : 'The key was not revoked.');
    } finally {
      setBusy(false);
    }
  }

  if (state === 'loading') {
    return <div className="sg-skeleton h-28 rounded-2xl" aria-hidden="true" />;
  }

  if (state === 'anon') {
    return (
      <div className="sg-panel p-5">
        <p className="text-sm text-muted">
          Sign in to create an API key. Anonymous calls still work — a key only raises the limit
          and ties usage to you instead of your IP.
        </p>
        <a href={signInUrl(pathname || '/api-docs')} className="sg-btn sg-btn-ghost mt-4">
          Sign in with GitHub
        </a>
      </div>
    );
  }

  return (
    <div className="sg-panel p-5">
      <form onSubmit={create} className="flex flex-wrap items-end gap-3">
        <div className="min-w-[14rem] flex-1">
          <label htmlFor="key-name" className="sg-label">
            Name this key
          </label>
          <input
            id="key-name"
            className="sg-input mt-2 w-full rounded-xl border border-neon-pink/30 bg-ink-raised px-3 py-2"
            placeholder="readme-badge"
            value={name}
            onChange={(event) => setName(event.target.value)}
            maxLength={64}
          />
        </div>
        <button type="submit" className="sg-btn sg-btn-primary" disabled={busy || !name.trim()}>
          Create key
        </button>
      </form>

      {secret ? (
        <div className="mt-4 rounded-xl border border-neon-sun/50 bg-neon-sun/5 p-3">
          <p className="sg-label text-neon-sun">Copy it now — it is not shown again</p>
          <div className="mt-2 flex items-center gap-2">
            <code className="flex-1 overflow-x-auto rounded-lg bg-ink-deep px-3 py-2 text-xs text-cream">
              {secret}
            </code>
            <button
              type="button"
              className="sg-btn sg-btn-quiet text-xs"
              onClick={() => void navigator.clipboard.writeText(secret).catch(() => undefined)}
            >
              Copy
            </button>
          </div>
        </div>
      ) : null}

      <p aria-live="polite" className="mt-3 min-h-[1.1rem] text-sm text-neon-sun">
        {message}
      </p>

      {keys.length === 0 ? (
        <p className="text-sm text-muted">
          No keys yet. The default limit without one is {limit} requests an hour.
        </p>
      ) : (
        <ul className="mt-1 flex flex-col gap-2">
          {keys.map((key) => (
            <li
              key={key.id}
              className={`sg-panel-flat flex flex-wrap items-center justify-between gap-3 p-3 ${
                key.is_active ? '' : 'opacity-60'
              }`}
            >
              <div className="min-w-0">
                <p className="font-display text-sm text-cream">
                  {key.name}{' '}
                  <code className="ml-1 text-xs text-muted">{key.prefix}…</code>
                </p>
                <p className="text-xs text-muted">
                  {key.rate_limit_per_hour}/hour · {key.request_count} calls ·{' '}
                  {key.last_used_at ? `last used ${relativeTime(key.last_used_at)}` : 'never used'}
                </p>
              </div>
              {key.is_active ? (
                <button
                  type="button"
                  className="sg-btn sg-btn-quiet text-xs"
                  disabled={busy}
                  onClick={() => void revoke(key)}
                >
                  Revoke
                </button>
              ) : (
                <span className="sg-chip text-xs">Revoked</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
