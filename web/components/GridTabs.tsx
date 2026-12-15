import Link from 'next/link';

/**
 * The sub-navigation shared by the pages that are about *your* standing rather
 * than one profile. Kept as plain links, not a tab widget, because each one is
 * a real page with its own URL.
 */

const TABS: [string, string][] = [
  ['/garage', 'Garage'],
];

export function GridTabs({ active }: { active: string }) {
  return (
    <nav aria-label="Sections" className="flex gap-7 border-b border-neon-pink/15">
      {TABS.map(([href, label]) => (
        <Link
          key={href}
          href={href}
          className="sg-subtab"
          aria-current={href === active ? 'page' : undefined}
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
