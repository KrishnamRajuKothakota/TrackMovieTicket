import { Bell, ChevronRight } from 'lucide-react';
import type { AlertRule, Movie } from '../types';
import { formatReleaseLabel } from '../lib/dates';
import { MoviePoster } from './MoviePoster';

interface HomeScreenProps {
  nowShowing: Movie[];
  upcoming: Movie[];
  alerts: AlertRule[];
  onSelectMovie: (movie: Movie) => void;
  source: string;
}

function MovieRow({
  movie,
  alertCount,
  onClick,
  metaLabel,
}: {
  movie: Movie;
  alertCount: number;
  onClick: () => void;
  metaLabel: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="group flex w-full items-center gap-3.5 rounded-2xl border border-white/[0.07] bg-[#13151B]/90 p-3 text-left transition-all hover:border-[#E5A93B]/35 hover:bg-[#191C24] active:scale-[0.99]"
    >
      <MoviePoster movie={movie} size="sm" />

      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <h3 className="truncate text-[16px] font-semibold leading-snug text-[#F4F2EE]">
            {movie.title}
          </h3>
          {alertCount > 0 && (
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[#E5A93B]/15 px-2 py-0.5 text-[11px] font-medium text-[#E5A93B]">
              <Bell className="h-3 w-3" />
              {alertCount}
            </span>
          )}
        </div>

        <p className="mt-1 truncate text-[13px] text-[#9B9CA4]">
          {movie.languages.join(' · ')}
        </p>

        <div className="mt-1.5 flex items-center gap-2 text-[12px]">
          <span className="text-[#C8C6C0]">{metaLabel}</span>
          {movie.formats.length > 0 && (
            <>
              <span className="text-white/20">•</span>
              <span className="truncate text-[#8B8C94]">
                {movie.formats.slice(0, 3).join(', ')}
                {movie.formats.length > 3 ? ` +${movie.formats.length - 3}` : ''}
              </span>
            </>
          )}
        </div>
      </div>

      <ChevronRight className="h-4.5 w-4.5 shrink-0 text-white/25 transition-transform group-hover:translate-x-0.5 group-hover:text-[#E5A93B]" />
    </button>
  );
}

export function HomeScreen({
  nowShowing,
  upcoming,
  alerts,
  onSelectMovie,
  source,
}: HomeScreenProps) {
  const countAlerts = (movieId: string) =>
    alerts.filter((a) => a.movieId === movieId).length;

  return (
    <div className="animate-view space-y-8 pb-10">
      {/* A. Now Showing */}
      <section aria-labelledby="now-showing-heading">
        <div className="mb-3.5 flex items-baseline justify-between">
          <h2
            id="now-showing-heading"
            className="text-[12px] font-semibold uppercase tracking-[0.14em] text-[#E5A93B]"
          >
            Now Showing
          </h2>
          <span className="text-[12px] text-[#7D7F87]">{nowShowing.length} movies</span>
        </div>

        {nowShowing.length === 0 ? (
          <div className="rounded-2xl border border-white/[0.07] bg-[#13151B] px-4 py-8 text-center text-sm text-[#8B8C94]">
            No currently running movies found for Hyderabad.
          </div>
        ) : (
          <div className="space-y-2.5">
            {nowShowing.map((movie) => (
              <MovieRow
                key={movie.id}
                movie={movie}
                alertCount={countAlerts(movie.id)}
                onClick={() => onSelectMovie(movie)}
                metaLabel={movie.certificate ? `${movie.certificate}${movie.duration ? ` · ${movie.duration}` : ''}` : movie.duration ?? 'In cinemas'}
              />
            ))}
          </div>
        )}
      </section>

      {/* B. Upcoming (Next 10 Days) */}
      <section aria-labelledby="upcoming-heading">
        <div className="mb-3.5 flex items-baseline justify-between">
          <h2
            id="upcoming-heading"
            className="text-[12px] font-semibold uppercase tracking-[0.14em] text-[#E5A93B]"
          >
            Upcoming (Next 10 Days)
          </h2>
          <span className="text-[12px] text-[#7D7F87]">{upcoming.length} movies</span>
        </div>

        {upcoming.length === 0 ? (
          <div className="rounded-2xl border border-white/[0.07] bg-[#13151B] px-4 py-8 text-center text-sm text-[#8B8C94]">
            No releases scheduled in the next 10 days.
          </div>
        ) : (
          <div className="space-y-2.5">
            {upcoming.map((movie) => (
              <MovieRow
                key={movie.id}
                movie={movie}
                alertCount={countAlerts(movie.id)}
                onClick={() => onSelectMovie(movie)}
                metaLabel={formatReleaseLabel(movie.releaseDate)}
              />
            ))}
          </div>
        )}
      </section>

      <footer className="pt-2 text-center text-[11px] leading-relaxed text-[#64666E]">
        {source === 'live_apify'
          ? 'Live Hyderabad BookMyShow data (via Apify)'
          : source === 'live_serpapi'
          ? 'Live Hyderabad Google Showtimes data (via SerpAPI)'
          : source === 'live_feed'
          ? 'Live Hyderabad showtimes feed'
          : source === 'tmdb'
          ? 'Live India movies via TMDB · Add APIFY_TOKEN or SERPAPI_API_KEY for real-time Hyderabad formats & tickets'
          : 'Hyderabad listings (as of 24 Dec 2026) · Add APIFY_TOKEN or SERPAPI_API_KEY for real-time BMS data'}
      </footer>
    </div>
  );
}
