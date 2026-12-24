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

/**
 * Computes selectable dates for a movie in Hyderabad (up to next 10 days from today
 * for now_showing, or releaseDate..releaseDate+6 for upcoming).
 */
export function getAvailableDatesForMovie(movie: Movie): string[] {
  if (movie.availableDates && movie.availableDates.length > 0) {
    return movie.availableDates;
  }

  const today = getTodayIST();
  if (movie.status === 'now_showing') {
    return Array.from({ length: 7 }, (_, i) => addDaysISO(today, i));
  }

  const start = diffDaysISO(today, movie.releaseDate) >= 0 ? movie.releaseDate : today;
  return Array.from({ length: 6 }, (_, i) => addDaysISO(start, i));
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
