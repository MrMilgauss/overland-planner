// A plan is named by the day and time it was made (D491, D501): in the browser's zone, fixed English names, 24-hour.
// Same day "Today, 14:32"; the day before "Yesterday, 18:10"; earlier this year "Thu 3 Dec, 09:15"; another year
// "12 Nov 2025, 09:15". A time ahead of `now` (clock skew) reads as its date, Today when the same day.

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const two = (value: number): string => String(value).padStart(2, '0');

const sameDay = (a: Date, b: Date): boolean =>
  a.getFullYear() === b.getFullYear() &&
  a.getMonth() === b.getMonth() &&
  a.getDate() === b.getDate();

function dayBefore(day: Date): Date {
  return new Date(day.getFullYear(), day.getMonth(), day.getDate() - 1, 12);
}

/** `iso` is the run's `created_at` ("+00:00" or "Z", both UTC); `now` is injectable for tests. */
export function planWhen(iso: string, now: Date = new Date()): string {
  const made = new Date(iso);
  const time = `${two(made.getHours())}:${two(made.getMinutes())}`;
  if (sameDay(made, now)) return `Today, ${time}`;
  if (made < now && sameDay(made, dayBefore(now))) return `Yesterday, ${time}`;
  const day = `${made.getDate()} ${MONTHS[made.getMonth()]}`;
  if (made.getFullYear() === now.getFullYear()) return `${DAYS[made.getDay()]} ${day}, ${time}`;
  return `${day} ${made.getFullYear()}, ${time}`;
}

/** A stored run's name: planWhen of its `created_at`, empty for a run stored without one (D498). */
export function storedPlanWhen(createdAt: string | null | undefined): string {
  return createdAt ? planWhen(createdAt) : '';
}
