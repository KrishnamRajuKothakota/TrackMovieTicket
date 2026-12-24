import { ArrowLeft, Bell, Calendar, Film, Globe2 } from 'lucide-react';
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
              {movie.formats.join(', ')}
            </p>
          </div>
        </div>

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

      <div className="safe-bottom mt-auto pt-8">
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
