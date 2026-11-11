import { BibleReader } from '@/features/bible/ui/BibleReader';
import { tauriBibleRepository } from '@/infrastructure/sqlite/TauriBibleRepository';

export function App() {
  return <BibleReader repository={tauriBibleRepository} />;
}
