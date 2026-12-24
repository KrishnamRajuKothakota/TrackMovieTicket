import { Bell, ExternalLink, Trash2, X } from 'lucide-react';
import type { AlertRule } from '../types';
import { formatFullDate } from '../lib/dates';

interface AlertsDrawerProps {
  open: boolean;
  alerts: AlertRule[];
  onClose: () => void;
  onDelete: (id: string) => void;
}

export function AlertsDrawer({
  open,
  alerts,
  onClose,
  onDelete,
}: AlertsDrawerProps) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 backdrop-blur-xs sm:items-center sm:p-4"
      onClick={onClose}
    >
      <div
        className="safe-bottom flex max-h-[82dvh] w-full max-w-md flex-col overflow-hidden rounded-t-3xl border border-white/10 bg-[#111318] sm:rounded-3xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-4">
          <div className="flex items-center gap-2">
            <Bell className="h-4.5 w-4.5 text-[#E5A93B]" />
            <h2 className="text-[16px] font-semibold text-[#F4F2EE]">
              Active Alerts ({alerts.length})
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close alerts"
            className="rounded-full p-1.5 text-[#8B8C94] transition hover:bg-white/10 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          {alerts.length === 0 ? (
            <p className="py-10 text-center text-[14px] text-[#8B8C94]">
              No active alerts yet. Pick a movie to set one.
            </p>
          ) : (
            <div className="space-y-3">
              {alerts.map((alert) => {
                const isOpen = alert.status === 'triggered';
                const bookingLink =
                  alert.districtUrl ||
                  alert.bmsUrl ||
                  `https://www.district.in/movies/hyderabad-movie-tickets`;
                return (
                  <div
                    key={alert.id}
                    className="rounded-2xl border border-white/[0.08] bg-[#161922] p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ${
                              isOpen
                                ? 'bg-[#34D399]/15 text-[#34D399]'
                                : 'bg-[#E5A93B]/15 text-[#E5A93B]'
                            }`}
                          >
                            {isOpen ? 'Tickets Open' : 'Monitoring'}
                          </span>
                          {alert.specialScreensOnly && (
                            <span className="inline-flex rounded-full border border-[#E5A93B]/30 bg-[#E5A93B]/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] text-[#E5A93B]">
                              Special Screens Only
                            </span>
                          )}
                        </div>
                        <h3 className="mt-1.5 text-[15px] font-semibold text-white">
                          {alert.movieTitle}
                        </h3>
                        <p className="mt-0.5 text-[12px] text-[#9B9CA4]">
                          {alert.language} · {alert.format} · {formatFullDate(alert.date)}
                        </p>
                      </div>

                      <button
                        type="button"
                        onClick={() => onDelete(alert.id)}
                        aria-label={`Remove alert for ${alert.movieTitle}`}
                        className="rounded-lg p-1.5 text-[#7D7F87] transition hover:bg-red-500/15 hover:text-red-300"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>

                    <ul className="mt-3 space-y-1 border-t border-white/[0.06] pt-2.5 text-[13px] text-[#C8C6C0]">
                      {alert.theatres.map((t) => {
                        const opened = alert.theatreStates[t.id] === 'open';
                        return (
                          <li key={t.id} className="flex items-center justify-between gap-2">
                            <span className="truncate">{t.name}</span>
                            {opened && (
                              <span className="shrink-0 text-[11px] font-medium text-[#34D399]">
                                Open
                              </span>
                            )}
                          </li>
                        );
                      })}
                    </ul>

                    {isOpen && (
                      <a
                        href={bookingLink}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-3 inline-flex items-center gap-1.5 text-[12px] font-medium text-[#34D399] hover:underline"
                      >
                        Book Tickets
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
