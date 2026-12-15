'use client';

/**
 * The delete button.
 *
 * Deliberately a two-step confirmation with the handle typed out: this removes
 * the profile, every snapshot and every match, and there is
 * no undo.
 */

import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';

import { deleteAccount, getMe, signInUrl, SigilApiError } from '@/lib/api';

export function DeleteMyData() {
  const router = useRouter();
  const pathname = usePathname();
  const [login, setLogin] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [confirm, setConfirm] = useState('');
  const [arming, setArming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    getMe()
      .then((me) => setLogin(me.authenticated && me.user ? me.user.login : null))
      .catch(() => setLogin(null))
      .finally(() => setChecked(true));
  }, []);

  async function remove() {
    setBusy(true);
    try {
      await deleteAccount();
      setMessage('Deleted. Everything Sigil held about you is gone.');
      setLogin(null);
      setArming(false);
      setTimeout(() => router.push('/'), 1800);
    } catch (error) {
      setMessage(
        error instanceof SigilApiError ? error.message : 'The deletion did not go through.',
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="sg-panel border-neon-orange/40 p-5">
      <h2 className="font-display text-xl uppercase text-cream">Delete everything</h2>

      {!checked ? (
        <div className="sg-skeleton mt-4 h-10 rounded-full" aria-hidden="true" />
      ) : !login ? (
        <>
          <p className="mt-2 text-sm text-muted">
            Sign in with the GitHub account you want removed. Sigil needs to know it is yours.
          </p>
          <a href={signInUrl(pathname || '/privacy')} className="sg-btn sg-btn-ghost mt-4 w-full justify-center">
            Sign in with GitHub
          </a>
        </>
      ) : !arming ? (
        <>
          <p className="mt-2 text-sm text-muted">
            This removes your account, your garage, your API keys, the profile for @{login}, every
            score snapshot and every race. It cannot be undone.
          </p>
          <button
            type="button"
            className="sg-btn sg-btn-ghost mt-4 w-full justify-center border-neon-orange/60 text-neon-orange"
            onClick={() => setArming(true)}
          >
            Delete my data
          </button>
        </>
      ) : (
        <>
          <label htmlFor="confirm-handle" className="sg-label mt-3 block">
            Type <span className="text-cream">{login}</span> to confirm
          </label>
          <input
            id="confirm-handle"
            className="sg-input mt-2 w-full rounded-xl border border-neon-orange/50 bg-ink-raised px-3 py-2"
            value={confirm}
            autoComplete="off"
            onChange={(event) => setConfirm(event.target.value)}
          />
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              className="sg-btn sg-btn-primary flex-1 justify-center"
              disabled={busy || confirm.trim().toLowerCase() !== login.toLowerCase()}
              onClick={() => void remove()}
            >
              {busy ? 'Deleting…' : 'Delete permanently'}
            </button>
            <button
              type="button"
              className="sg-btn sg-btn-quiet"
              onClick={() => {
                setArming(false);
                setConfirm('');
              }}
            >
              Cancel
            </button>
          </div>
        </>
      )}

      <p aria-live="polite" className="mt-3 min-h-[1.1rem] text-sm text-neon-sun">
        {message}
      </p>
    </section>
  );
}
