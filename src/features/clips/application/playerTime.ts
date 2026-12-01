export function formatPlayerTime(milliseconds: number): string {
  const value = Math.max(0, Math.round(milliseconds));
  const millis = String(value % 1000).padStart(3, '0');
  const seconds = String(Math.floor(value / 1000) % 60).padStart(2, '0');
  const minutes = Math.floor(value / 60000);
  if (minutes < 60) return `${String(minutes).padStart(2, '0')}:${seconds}.${millis}`;
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}:${seconds}.${millis}`;
}

export function parsePlayerTime(text: string): number {
  if (!/^\d{1,3}:\d{2}(?::\d{2})?(?:[.,]\d{1,3})?$/.test(text)) return NaN;
  const parts = text.replace(',', '.').split(':').map(Number);
  if (parts.slice(1).some(value => value >= 60)) return NaN;
  return Math.round(parts.reduce((seconds, value) => seconds * 60 + value, 0) * 1000);
}
