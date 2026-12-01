// A duration Marco types in the details dialogs (his own duration of a trail, the visit time of a place): "h:mm" or
// whole minutes; empty clears it.

/** Minutes from "3:00", "0:45" or "90"; null when empty; undefined when it cannot be read. */
export function minutesFrom(text: string): number | null | undefined {
  const typed = text.trim();
  if (typed === '') return null;
  const clock = /^(\d{1,2}):([0-5]\d)$/.exec(typed);
  if (clock) return Number(clock[1]) * 60 + Number(clock[2]);
  return /^\d{1,4}$/.test(typed) ? Number(typed) : undefined;
}

/** "3:00" for 180; empty for none. */
export function minutesText(minutes: number | null): string {
  if (minutes === null) return '';
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
}
