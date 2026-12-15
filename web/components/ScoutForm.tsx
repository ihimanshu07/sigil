'use client';

import { useRouter } from 'next/navigation';
import { useRef, useState } from 'react';

type Mode = 'solo' | 'versus';

/**
 * The scout box.
 *
 * Validation mirrors the API's rule so an obviously wrong handle is rejected
 * before a request is made, and the message matches what the server would have
 * said.
 */
const HANDLE_RE = /^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}$/;

function clean(value: string): string {
  let candidate = value.trim().replace(/^@/, '');
  if (candidate.includes('github.com/')) {
    candidate = candidate.split('github.com/')[1] ?? '';
  }
  return candidate.split('/')[0]?.split('?')[0]?.trim() ?? '';
}

export function ScoutForm({
  initialMode = 'solo',
}: {
  initialMode?: Mode;
}) {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>(initialMode);
  const [primary, setPrimary] = useState('');
  const [rival, setRival] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const primaryRef = useRef<HTMLInputElement>(null);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);

    const a = clean(primary);
    if (!a) {
      setError('Enter a GitHub username.');
      primaryRef.current?.focus();
      return;
    }
    if (!HANDLE_RE.test(a)) {
      setError('GitHub usernames use letters, numbers and single hyphens only.');
      return;
    }

    if (mode === 'versus') {
      const b = clean(rival);
      if (!b) {
        setError('Enter a second username to race against.');
        return;
      }
      if (!HANDLE_RE.test(b)) {
        setError('That second username is not valid.');
        return;
      }
      if (a.toLowerCase() === b.toLowerCase()) {
        setError('Pick two different profiles to race.');
        return;
      }
      setPending(true);
      router.push(`/versus/${a}/${b}`);
      return;
    }

    setPending(true);
    router.push(`/${a}`);
  }

  return (
    <form onSubmit={submit} className="w-full" data-tour="scout">
      {/* Underlined text tabs: the mode is a heading for the field below it,
          not a pair of buttons competing with the submit. */}
      <div role="tablist" aria-label="Scouting mode" className="flex gap-7 border-b border-neon-pink/20">
        {(
          [
            ['solo', 'My card'],
            ['versus', 'Head to head'],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={mode === value}
            className="sg-tab px-0"
            onClick={() => {
              setMode(value);
              setError(null);
            }}
          >
            {label}
          </button>
        ))}
      </div>

      <div className="mt-6 flex flex-col gap-3">
        <Field
          ref={primaryRef}
          id="scout-primary"
          label={mode === 'versus' ? 'First GitHub username' : 'GitHub username'}
          value={primary}
          onChange={setPrimary}
          placeholder={mode === 'versus' ? 'first username' : 'github username'}
          action={mode === 'versus' ? null : pending ? 'Scouting…' : 'Scout'}
          pending={pending}
          autoFocus
        />
        {mode === 'versus' ? (
          <Field
            id="scout-rival"
            label="Rival's GitHub username"
            value={rival}
            onChange={setRival}
            placeholder="their username"
            action={pending ? 'Racing…' : 'Race'}
            pending={pending}
          />
        ) : null}
      </div>

      <p
        role="alert"
        aria-live="polite"
        className={`mt-2.5 text-sm ${error ? 'text-neon-orange' : 'sr-only'}`}
      >
        {error ?? ''}
      </p>

    </form>
  );
}

interface FieldProps {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  /** Submit-button text, or null for a field with no button of its own. */
  action?: string | null;
  pending?: boolean;
  autoFocus?: boolean;
}

const Field = function Field({
  ref,
  id,
  label,
  value,
  onChange,
  placeholder,
  action,
  pending,
  autoFocus,
}: FieldProps & { ref?: React.Ref<HTMLInputElement> }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-stretch">
      <div className="sg-field flex-1">
        <label htmlFor={id} className="sg-visually-hidden">
          {label}
        </label>
        <span aria-hidden="true" className="font-display text-xl text-neon-orange">
          @
        </span>
        <input
          ref={ref}
          id={id}
          name={id}
          className="sg-input"
          placeholder={placeholder}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          autoComplete="off"
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          // eslint-disable-next-line jsx-a11y/no-autofocus
          autoFocus={autoFocus}
        />
      </div>
      {action ? (
        <button
          type="submit"
          className="sg-btn sg-btn-primary shrink-0 justify-center px-8 py-3.5 text-base sm:py-0"
          disabled={pending}
        >
          {action}
          <span aria-hidden="true" className="ml-2">→</span>
        </button>
      ) : null}
    </div>
  );
};
