/**
 * The footer, cut back to the one line that has to be on every page.
 *
 * The navigation and support links used to live here; they were removed as
 * clutter. The disclaimer stays — it is a standing requirement of this
 * project, not decoration.
 */

export function SiteFooter() {
  return (
    <footer className="mt-20 border-t border-neon-pink/15 py-8 text-sm">
      <div className="sg-shell">
        <p className="font-semibold uppercase tracking-[0.2em] text-neon-soft/80">
          Not affiliated with GitHub or any game studio.
        </p>
      </div>
    </footer>
  );
}
