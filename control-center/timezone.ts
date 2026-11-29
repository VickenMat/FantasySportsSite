/** Computer-local presentation; EST is the owner's fallback (fixed UTC−05:00). */
export const FALLBACK_TIME_ZONE = 'Etc/GMT+5';
export function computerTimeZone(detect: () => unknown = () => Intl.DateTimeFormat().resolvedOptions().timeZone): string {
  try {
    const value = detect();
    if (typeof value === 'string' && value.trim()) {
      new Intl.DateTimeFormat('en-US', {timeZone: value}).format();
      return value;
    }
  } catch { /* Missing or invalid OS/browser zone uses the requested EST fallback. */ }
  return FALLBACK_TIME_ZONE;
}
export function resolveTimeZone(value?: string): string {
  return value === undefined ? computerTimeZone() : computerTimeZone(() => value);
}
