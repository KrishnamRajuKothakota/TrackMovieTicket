import { useMemo, useState } from 'react';
import { Heart, Search, X } from 'lucide-react';
import type { Theatre } from '../types';

interface WishlistDrawerProps {
  open: boolean;
  theatres: Theatre[];
  likedIds: string[];
  onToggleLike: (theatreId: string) => void;
  onClose: () => void;
}

export function WishlistDrawer({
  open,
  theatres,
  likedIds,
  onToggleLike,
  onClose,
}: WishlistDrawerProps) {
  const [query, setQuery] = useState('');

  const likedSet = useMemo(() => new Set(likedIds), [likedIds]);

  const sorted = useMemo(() => {
    const q = query.trim().toLowerCase();
    return theatres
      .filter((t) =>
        !q
          ? true
          : t.name.toLowerCase().includes(q) ||
            t.area.toLowerCase().includes(q) ||
            t.formats.some((f) => f.toLowerCase().includes(q))
      )
      .sort((a, b) => {
        const la = likedSet.has(a.id) ? 0 : 1;
        const lb = likedSet.has(b.id) ? 0 : 1;
        if (la !== lb) return la - lb;
        return a.name.localeCompare(b.name);
      });
  }, [theatres, likedSet, query]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 backdrop-blur-xs sm:items-center sm:p-4"
      onClick={onClose}
    >
      <div
        className="safe-bottom flex max-h-[85dvh] w-full max-w-md flex-col overflow-hidden rounded-t-3xl border border-white/10 bg-[#111318] sm:rounded-3xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-4">
          <div className="flex items-center gap-2">
            <Heart className="h-4.5 w-4.5 fill-[#E5A93B] text-[#E5A93B]" />
            <h2 className="text-[16px] font-semibold text-[#F4F2EE]">
              Theatre Wishlist ({likedIds.length})
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close theatre wishlist"
            className="rounded-full p-1.5 text-[#8B8C94] transition hover:bg-white/10 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="border-b border-white/[0.06] px-5 py-3">
          <p className="mb-2.5 text-[12px] text-[#8B8C94]">
            Liked theatres jump to the top when setting an alert, especially when screening that movie.
          </p>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#7D7F87]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search name, area, or PCX / Dolby / HDR..."
              className="w-full rounded-xl border border-white/[0.08] bg-[#181B23] py-2.5 pl-10 pr-3.5 text-[13px] text-white placeholder:text-[#6E7079] focus:border-[#E5A93B]/60 focus:outline-none"
            />
          </div>
        </div>

        <div className="flex-1 divide-y divide-white/[0.06] overflow-y-auto px-5">
          {sorted.map((t) => {
            const liked = likedSet.has(t.id);
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => onToggleLike(t.id)}
                className="flex w-full items-center justify-between gap-3 py-3.5 text-left transition hover:opacity-90"
              >
                <div className="min-w-0 flex-1">
                  <p
                    className={`truncate text-[14px] ${
                      liked ? 'font-semibold text-white' : 'text-[#D8D6D0]'
                    }`}
                  >
                    {t.name}
                  </p>
                  <p className="mt-0.5 truncate text-[11px] text-[#8B8C94]">
                    {t.area}
                    {t.formats.length > 0 ? ` · ${t.formats.slice(0, 4).join(', ')}` : ''}
                  </p>
                </div>
                <span className="shrink-0 rounded-full p-1.5">
                  <Heart
                    className={`h-4.5 w-4.5 transition ${
                      liked
                        ? 'fill-[#E5A93B] text-[#E5A93B]'
                        : 'text-[#6E7079]'
                    }`}
                  />
                </span>
              </button>
            );
          })}

          {sorted.length === 0 && (
            <p className="py-10 text-center text-[13px] text-[#8B8C94]">
              No theatres match "{query}".
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
