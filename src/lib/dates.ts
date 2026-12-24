import type { Movie } from '../types';

const IST_TIMEZONE = 'Asia/Kolkata';

/**
 * Returns today's date in Hyderabad (IST) formatted as YYYY-MM-DD.
 */
export function getTodayIST(): string {
  const formatter = new Intl.DateTimeFormat('en-CA', {
    timeZone: IST_TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  return formatter.format(new Date());
}

/**
 * Adds a number of days to a YYYY-MM-DD string using UTC calendar arithmetic
 * so timezone offsets never shift the day.
 */
export function addDaysISO(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.toISOString().slice(0, 10);
}

/**
 * Signed difference in whole calendar days: target - base.
 */
export function diffDaysISO(baseISO: string, targetISO: string): number {
  const [by, bm, bd] = baseISO.split('-').map(Number);
  const [ty, tm, td] = targetISO.split('-').map(Number);
  const baseMs = Date.UTC(by, bm - 1, bd);
  const targetMs = Date.UTC(ty, tm - 1, td);
  return Math.round((targetMs - baseMs) / 86_400_000);
}

/**
 * Normalizes a sample movie's releaseDate relative to today (IST) so sample mode
 * always demonstrates accurate "Now Showing" and "Upcoming (Next 10 Days)".
 * Live catalog entries (source !== 'sample') keep their exact release dates.
 */
export function normalizeMoviesForToday(movies: Movie[], source: string): Movie[] {
  const today = getTodayIST();
  if (source !== 'sample') {
    return movies.filter((m) => {
      if (m.status === 'upcoming') {
        const diff = diffDaysISO(today, m.releaseDate);
        return diff >= 0 && diff <= 10;
      }
      return true;
    });
  }

  return movies.map((m) => {
    if (typeof m.dayOffset === 'number') {
      return {
        ...m,
        releaseDate: addDaysISO(today, m.dayOffset),
      };
    }
    return m;
  });
}

export const TRACKING_FUTURE_DAYS = 15;

/**
 * Computes selectable dates for a movie in Hyderabad up to 15 days in the future
 * from today (IST), including dates whose bookings have NOT opened yet so users
 * can track upcoming days (e.g. next Monday) before tickets go live.
 */
export function getAvailableDatesForMovie(movie: Movie): string[] {
  const today = getTodayIST();
  const maxDate = addDaysISO(today, TRACKING_FUTURE_DAYS);

  const start =
    movie.status === 'upcoming' && diffDaysISO(today, movie.releaseDate) > 0
      ? movie.releaseDate
      : today;

  // Always include at least the release date if it falls past today+15
  const totalDays = Math.max(0, diffDaysISO(start, maxDate));
  const generated = Array.from({ length: totalDays + 1 }, (_, i) => addDaysISO(start, i));

  // Preserve any extra explicit dates returned by a live feed without dropping future days
  const merged = new Set<string>(generated);
  for (const d of movie.availableDates ?? []) {
    if (d >= start && d <= maxDate) {
      merged.add(d);
    }
  }
  return Array.from(merged).sort();
}

export function formatShortDate(isoDate: string): string {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return new Intl.DateTimeFormat('en-IN', {
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(dt);
}

export function formatWeekday(isoDate: string): string {
  const today = getTodayIST();
  const diff = diffDaysISO(today, isoDate);
  if (diff === 0) return 'Today';
  if (diff === 1) return 'Tomorrow';

  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return new Intl.DateTimeFormat('en-IN', {
    weekday: 'short',
    timeZone: 'UTC',
  }).format(dt);
}

export function formatFullDate(isoDate: string): string {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return new Intl.DateTimeFormat('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(dt);
}

export function formatReleaseLabel(isoDate: string): string {
  const today = getTodayIST();
  const diff = diffDaysISO(today, isoDate);
  if (diff === 0) return 'Releases today';
  if (diff === 1) return 'Tomorrow';
  if (diff > 1 && diff <= 10) return `In ${diff} days · ${formatShortDate(isoDate)}`;
  return formatShortDate(isoDate);
}
