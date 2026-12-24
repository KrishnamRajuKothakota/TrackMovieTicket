import type { Movie } from '../types';

interface MoviePosterProps {
  movie: Movie;
  size?: 'sm' | 'lg';
}

export function MoviePoster({ movie, size = 'sm' }: MoviePosterProps) {
  const accent = movie.accent ?? '#E5A93B';
  const initials = movie.title
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? '')
    .join('');

  if (movie.posterUrl) {
    return (
      <div
        className={
          size === 'lg'
            ? 'relative h-48 w-34 shrink-0 overflow-hidden rounded-xl border border-white/10 bg-[#151820] shadow-2xl'
            : 'relative h-20 w-14 shrink-0 overflow-hidden rounded-lg border border-white/10 bg-[#151820]'
        }
      >
        <img
          src={movie.posterUrl}
          alt={movie.title}
          className="h-full w-full object-cover"
          loading="lazy"
        />
      </div>
    );
  }

  return (
    <div
      className={
        size === 'lg'
          ? 'relative flex h-48 w-34 shrink-0 flex-col justify-between overflow-hidden rounded-xl border border-white/12 p-3.5 shadow-2xl'
          : 'relative flex h-20 w-14 shrink-0 flex-col justify-between overflow-hidden rounded-lg border border-white/12 p-2'
      }
      style={{
        background: `linear-gradient(155deg, ${accent}38 0%, #14161D 58%, #0E1015 100%)`,
      }}
    >
      <div
        className="pointer-events-none absolute -right-5 -top-5 h-16 w-16 rounded-full blur-2xl"
        style={{ backgroundColor: accent, opacity: 0.45 }}
      />
      <div className="relative flex items-center justify-between">
        <span
          className={
            size === 'lg'
              ? 'h-1.5 w-6 rounded-full'
              : 'h-1 w-4 rounded-full'
          }
          style={{ backgroundColor: accent }}
        />
      </div>
      <div className="relative">
        <p
          className={
            size === 'lg'
              ? 'font-serif text-4xl leading-none tracking-tight text-white/90'
              : 'font-serif text-xl leading-none tracking-tight text-white/90'
          }
        >
          {initials}
        </p>
        {size === 'lg' && (
          <p className="mt-1.5 truncate text-[10px] font-medium uppercase tracking-[0.14em] text-white/55">
            Hyderabad
          </p>
        )}
      </div>
    </div>
  );
}
