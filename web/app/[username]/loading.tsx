/** Skeleton for the card page while the scout or the stored card resolves. */
export default function LoadingCard() {
  return (
    <main className="sg-shell py-8 sm:py-12" aria-busy="true" aria-live="polite">
      <p className="sr-only">Loading this card…</p>
      <div className="sg-skeleton h-3 w-28 rounded-full" />
      <div className="mt-5 flex flex-wrap items-end justify-between gap-6">
        <div className="flex-1">
          <div className="sg-skeleton h-10 w-72 max-w-full rounded-lg" />
          <div className="sg-skeleton mt-3 h-3 w-48 rounded-full" />
        </div>
        <div className="flex gap-2">
          <div className="sg-skeleton h-8 w-28 rounded-full" />
          <div className="sg-skeleton h-8 w-24 rounded-full" />
        </div>
      </div>

      <div className="mt-8 flex gap-6 border-b border-neon-pink/20 pb-3">
        {['CARD', 'DATA', 'AWARDS'].map((label) => (
          <div key={label} className="sg-skeleton h-3 w-16 rounded-full" />
        ))}
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-[auto_1fr]">
        <div className="sg-skeleton mx-auto h-[605px] w-full max-w-[400px] rounded-[2rem] lg:mx-0" />
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-2">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="sg-skeleton h-9 w-32 rounded-full" />
            ))}
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="sg-skeleton h-16 rounded-xl" />
            ))}
          </div>
          <div className="sg-skeleton h-20 rounded-xl" />
        </div>
      </div>
    </main>
  );
}
