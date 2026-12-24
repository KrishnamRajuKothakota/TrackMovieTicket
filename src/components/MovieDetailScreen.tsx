import { ArrowLeft, Bell, Calendar, ExternalLink, Film, Globe2 } from 'lucide-react';
import type { Movie } from '../types';
import { formatFullDate } from '../lib/dates';
import { MoviePoster } from './MoviePoster';

interface MovieDetailScreenProps {
  movie: Movie;
  onBack: () => void;
  onSetAlert: () => void;
}

export function MovieDetailScreen({
  movie,
  onBack,
  onSetAlert,
}: MovieDetailScreenProps) {
  const bmsLink = `https://in.bookmyshow.com/explore/movies-hyderabad`;
  const districtLink =
    movie.districtUrl ||
    movie.bmsUrl ||
    `https://www.district.in/movies/hyderabad-movie-tickets`;
  const hasPerLangFormats =
    movie.formatsByLanguage && Object.keys(movie.formatsByLanguage).length > 0;

  return (
    <div className="animate-view flex min-h-[calc(100dvh-96px)] flex-col">
      <button
        type="button"
        onClick={onBack}
        className="mb-5 inline-flex w-fit items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#13151B] px-3 py-1.5 text-[13px] font-medium text-[#C8C6C0] transition hover:border-white/20 hover:text-white"
      >
        <ArrowLeft className="h-4 w-4" />
        Back
      </button>

      <div className="flex gap-4 sm:gap-5">
        <MoviePoster movie={movie} size="lg" />

        <div className="flex min-w-0 flex-1 flex-col justify-center">
          <span className="mb-2 inline-flex w-fit items-center rounded-full border border-[#E5A93B]/30 bg-[#E5A93B]/10 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-[#E5A93B]">
            {movie.status === 'now_showing' ? 'Now Showing' : 'Upcoming'}
          </span>

          <h1 className="font-serif text-[32px] leading-[1.08] tracking-tight text-[#F4F2EE]">
            {movie.title}
          </h1>

          <div className="mt-3 space-y-1.5 text-[13px] text-[#9B9CA4]">
            {movie.certificate && (
              <p>
                {movie.certificate}
                {movie.duration ? ` · ${movie.duration}` : ''}
              </p>
            )}
            <p className="text-[#C8C6C0]">Hyderabad, Telangana</p>
          </div>
        </div>
      </div>

      <div className="mt-7 divide-y divide-white/[0.07] rounded-2xl border border-white/[0.08] bg-[#13151B]">
        {hasPerLangFormats ? (
          <div className="flex items-start gap-3 p-4">
            <Film className="mt-0.5 h-4 w-4 shrink-0 text-[#E5A93B]" />
            <div className="min-w-0 flex-1">
              <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-[#7D7F87]">
                Languages & Formats
              </p>
              <div className="mt-2.5 space-y-2.5">
                {movie.languages.map((lang) => {
                  const fmts = movie.formatsByLanguage?.[lang] ?? [];
                  return (
                    <div key={lang}>
                      <p className="text-[13px] font-semibold text-[#F4F2EE]">{lang}</p>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {fmts.length > 0 ? (
                          fmts.map((fmt) => (
                            <span
                              key={`${lang}-${fmt}`}
                              className="rounded-md border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[11px] font-medium text-[#D8D6D0]"
                            >
                              {fmt}
                            </span>
                          ))
                        ) : (
                          <span className="text-[12px] text-[#7D7F87]">
                            Formats pending live feed
                          </span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="flex items-start gap-3 p-4">
              <Globe2 className="mt-0.5 h-4 w-4 shrink-0 text-[#E5A93B]" />
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-[#7D7F87]">
                  Languages
                </p>
                <p className="mt-1 text-[14px] text-[#F4F2EE]">
                  {movie.languages.join(', ')}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-3 p-4">
              <Film className="mt-0.5 h-4 w-4 shrink-0 text-[#E5A93B]" />
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-[#7D7F87]">
                  Formats
                </p>
                <p className="mt-1 text-[14px] text-[#F4F2EE]">
                  {movie.formats.length > 0
                    ? movie.formats.join(', ')
                    : 'Not provided by TMDB — connect APIFY_TOKEN or SERPAPI_API_KEY for live formats'}
                </p>
              </div>
            </div>
          </>
        )}

        <div className="flex items-start gap-3 p-4">
          <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-[#E5A93B]" />
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.1em] text-[#7D7F87]">
              Release Date
            </p>
            <p className="mt-1 text-[14px] text-[#F4F2EE]">
              {formatFullDate(movie.releaseDate)}
            </p>
          </div>
        </div>
      </div>

      {/* Direct live booking shortcuts */}
      <div className="mt-4 flex gap-2.5">
        <a
          href={bmsLink}
          target="_blank"
          rel="noreferrer"
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-white/[0.08] bg-[#13151B] px-3 py-2.5 text-[12px] font-medium text-[#C8C6C0] transition hover:border-white/20 hover:text-white"
        >
          BookMyShow
          <ExternalLink className="h-3.5 w-3.5" />
        </a>
        <a
          href={districtLink}
          target="_blank"
          rel="noreferrer"
          className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-white/[0.08] bg-[#13151B] px-3 py-2.5 text-[12px] font-medium text-[#C8C6C0] transition hover:border-white/20 hover:text-white"
        >
          District
          <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>

      <div className="safe-bottom mt-auto pt-6">
        <button
          type="button"
          onClick={onSetAlert}
          className="flex w-full items-center justify-center gap-2 rounded-2xl bg-[#E5A93B] px-5 py-4 text-[15px] font-semibold text-[#0B0C0F] shadow-lg shadow-[#E5A93B]/20 transition hover:bg-[#EEB652] active:scale-[0.99]"
        >
          <Bell className="h-4.5 w-4.5" />
          Set Alert
        </button>
      </div>
    </div>
  );
}
