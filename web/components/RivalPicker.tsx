'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';

const HANDLE_RE = /^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$/;

const clean = (value: string) => value.trim().replace(/^@/, '').replace(/\s+/g, '');

export function RivalPicker({ opponent }: { opponent: string }) {
  const router = useRouter();
  const [value, setValue] = useState('');
  const [error, setError] = useState<string | null>(null);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const handle = clean(value);
    if (!handle) {
      setError('Type a GitHub handle to race.');
      return;
    }
    if (!HANDLE_RE.test(handle)) {
      setError('That is not a GitHub handle — letters, numbers and single hyphens only.');
      return;
    }
    if (handle.toLowerCase() === opponent.toLowerCase()) {
      setError('A profile cannot race itself.');
      return;
    }
    setError(null);
    router.push(`/versus/${opponent}/${handle}`);
  }

  return (
    <form onSubmit={submit} noValidate>
      <label htmlFor="rival" className="sg-label">
        Their GitHub handle
      </label>
      <div className="sg-field mt-2">
        <span aria-hidden="true" className="pl-3 font-display text-lg text-neon-orange">
          @
        </span>
        <input
          id="rival"
          name="rival"
          className="sg-input"
          placeholder="handle"
          autoComplete="off"
          autoCapitalize="off"
          spellCheck={false}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? 'rival-error' : undefined}
          value={value}
          onChange={(event) => {
            setValue(event.target.value);
            if (error) setError(null);
          }}
        />
        <button type="submit" className="sg-btn sg-btn-primary m-1 px-5">
          Race
        </button>
      </div>
      <p id="rival-error" aria-live="polite" className="mt-2 min-h-[1.1rem] text-sm text-neon-orange">
        {error}
      </p>
    </form>
  );
}
