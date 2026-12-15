import type { Metadata } from 'next';

import { GarageView } from '@/components/GarageView';

export const metadata: Metadata = {
  title: 'Your garage · Sigil',
  description: 'The cards you have collected and the rivals you race.',
  alternates: { canonical: '/garage' },
  robots: { index: false },
};

export default function GaragePage() {
  return <GarageView />;
}
