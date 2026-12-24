import { useEffect, useMemo, useState } from 'react';
import { Bell, CheckCircle2, Heart, Settings } from 'lucide-react';
import type {
  AlertRule,
  AlertTheatreSelection,
  AlertsFilePayload,
  AppSettings,
  BookingState,
  Movie,
  MovieCatalog,
  Screen,
  Theatre,
  TheatreCatalog,
} from './types';
import { normalizeMoviesForToday } from './lib/dates';
import {
  createAlertId,
  loadLikedTheatres,
  loadLocalAlerts,
  loadSettings,
  saveLikedTheatres,
  saveLocalAlerts,
  saveSettings,
} from './lib/storage';
import { syncAlertsToGitHub } from './lib/githubSync';
import { HomeScreen } from './components/HomeScreen';
import { MovieDetailScreen } from './components/MovieDetailScreen';
import { AlertFlowScreen } from './components/AlertFlowScreen';
import { AlertsDrawer } from './components/AlertsDrawer';
import { WishlistDrawer } from './components/WishlistDrawer';
import { SettingsModal } from './components/SettingsModal';

export default function App() {
  const [screen, setScreen] = useState<Screen>('home');
  const [movies, setMovies] = useState<Movie[]>([]);
  const [catalogSource, setCatalogSource] = useState<string>('sample');
  const [theatres, setTheatres] = useState<Theatre[]>([]);
  const [selectedMovie, setSelectedMovie] = useState<Movie | null>(null);
  const [alerts, setAlerts] = useState<AlertRule[]>(() => loadLocalAlerts());
  const [likedTheatreIds, setLikedTheatreIds] = useState<string[]>(() => loadLikedTheatres());
  const [lastCheckedAt, setLastCheckedAt] = useState<string | null>(null);
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings());
  const [alertsOpen, setAlertsOpen] = useState(false);
  const [wishlistOpen, setWishlistOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>('');
  const [toast, setToast] = useState<string>('');

  const showToast = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => {
      setToast((current) => (current === msg ? '' : current));
    }, 3400);
  };

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      try {
        const [movieRes, theatreRes, remoteAlertsRes] = await Promise.all([
          fetch('./data/movies.json', { cache: 'no-store' }),
          fetch('./data/theatres_hyd.json', { cache: 'no-store' }),
          fetch('./data/alerts.json', { cache: 'no-store' }).catch(() => null),
        ]);

        if (!movieRes.ok || !theatreRes.ok) {
          throw new Error('Could not load Hyderabad movie catalog.');
        }

        const movieData = (await movieRes.json()) as MovieCatalog;
        const theatreData = (await theatreRes.json()) as TheatreCatalog;

        if (cancelled) return;
        setCatalogSource(movieData.source);
        setMovies(normalizeMoviesForToday(movieData.movies, movieData.source));
        setTheatres(theatreData.theatres);

        // Merge any backend-updated alert statuses (e.g. from GitHub Actions) into local state
        if (remoteAlertsRes && remoteAlertsRes.ok) {
          const remote = (await remoteAlertsRes.json()) as AlertsFilePayload;
          setLastCheckedAt(remote.lastCheckedAt ?? null);
          if (Array.isArray(remote.alerts) && remote.alerts.length > 0) {
            setAlerts((local) => {
              const map = new Map<string, AlertRule>();
              for (const item of local) map.set(item.id, item);
              for (const item of remote.alerts) {
                const existing = map.get(item.id);
                if (!existing || item.status === 'triggered') {
                  map.set(item.id, item);
                }
              }
              const merged = Array.from(map.values());
              saveLocalAlerts(merged);
              return merged;
            });
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load data.');
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    bootstrap();
    return () => {
      cancelled = true;
    };
  }, []);

  const nowShowing = useMemo(
    () => movies.filter((m) => m.status === 'now_showing'),
    [movies]
  );

  const upcoming = useMemo(
    () =>
      movies
        .filter((m) => m.status === 'upcoming')
        .sort((a, b) => a.releaseDate.localeCompare(b.releaseDate)),
    [movies]
  );

  const persistAlerts = async (nextAlerts: AlertRule[], toastMsg: string) => {
    setAlerts(nextAlerts);
    saveLocalAlerts(nextAlerts);
    showToast(toastMsg);

    if (settings.githubSync.enabled) {
      const syncResult = await syncAlertsToGitHub(settings.githubSync, nextAlerts);
      if (!syncResult.ok) {
        showToast(`${toastMsg} (Sync skipped: ${syncResult.detail})`);
      }
    }
  };

  const handleToggleLikeTheatre = (theatreId: string) => {
    setLikedTheatreIds((prev) => {
      const next = prev.includes(theatreId)
        ? prev.filter((id) => id !== theatreId)
        : [...prev, theatreId];
      saveLikedTheatres(next);
      return next;
    });
  };

  const handleConfirmAlert = async (selection: {
    language: string;
    format: string;
    date: string;
    theatres: AlertTheatreSelection[];
    specialScreensOnly: boolean;
  }) => {
    if (!selectedMovie) return;

    const initialStates: Record<string, BookingState> = {};
    for (const t of selection.theatres) {
      initialStates[t.id] = 'coming_soon';
    }

    const newAlert: AlertRule = {
      id: createAlertId(),
      movieId: selectedMovie.id,
      movieTitle: selectedMovie.title,
      language: selection.language,
      format: selection.format,
      date: selection.date,
      theatres: selection.theatres,
      theatreStates: initialStates,
      notifiedTheatres: [],
      specialScreensOnly: selection.specialScreensOnly,
      status: 'monitoring',
      createdAt: new Date().toISOString(),
      triggeredAt: null,
      districtUrl: selectedMovie.districtUrl,
      bmsUrl: selectedMovie.bmsUrl,
    };

    const next = [newAlert, ...alerts];
    setScreen('home');
    setSelectedMovie(null);
    await persistAlerts(next, `Alert active for ${newAlert.movieTitle}`);
  };

  const handleDeleteAlert = async (id: string) => {
    const next = alerts.filter((a) => a.id !== id);
    await persistAlerts(next, 'Alert removed');
  };

  const handleSaveSettings = (next: AppSettings) => {
    setSettings(next);
    saveSettings(next);
    showToast('Settings saved');
  };

  const resetHome = () => {
    setScreen('home');
    setSelectedMovie(null);
  };

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col px-4">
      {/* Minimal Header */}
      <header className="safe-top sticky top-0 z-30 -mx-4 mb-5 flex items-center justify-between border-b border-white/[0.06] bg-[#0B0C0F]/88 px-4 pb-3 backdrop-blur-md">
        <button
          type="button"
          onClick={resetHome}
          className="flex items-baseline gap-2 text-left"
        >
          <span className="font-serif text-[26px] leading-none tracking-tight text-[#F4F2EE]">
            Cinema
          </span>
          <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#8B8C94]">
            Hyderabad
          </span>
        </button>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setWishlistOpen(true)}
            aria-label="Theatre wishlist"
            className="relative flex h-9 items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#13151B] px-3 text-[12px] font-medium text-[#D8D6D0] transition hover:border-white/20 hover:text-white"
          >
            <Heart
              className={`h-3.5 w-3.5 ${
                likedTheatreIds.length > 0
                  ? 'fill-[#E5A93B] text-[#E5A93B]'
                  : 'text-[#9B9CA4]'
              }`}
            />
            <span className="tabular-nums">{likedTheatreIds.length}</span>
          </button>

          <button
            type="button"
            onClick={() => setAlertsOpen(true)}
            aria-label="Active alerts"
            className="relative flex h-9 items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#13151B] px-3 text-[12px] font-medium text-[#D8D6D0] transition hover:border-white/20 hover:text-white"
          >
            <Bell className="h-3.5 w-3.5 text-[#E5A93B]" />
            <span className="tabular-nums">{alerts.length}</span>
          </button>

          <button
            type="button"
            onClick={() => setSettingsOpen(true)}
            aria-label="Notification settings"
            className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.08] bg-[#13151B] text-[#9B9CA4] transition hover:border-white/20 hover:text-white"
          >
            <Settings className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1">
        {loading ? (
          <div className="space-y-3 py-4">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="h-24 animate-pulse rounded-2xl border border-white/[0.05] bg-[#13151B]"
              />
            ))}
          </div>
        ) : error ? (
          <div className="rounded-2xl border border-red-400/25 bg-red-500/10 p-5 text-center text-sm text-red-200">
            {error}
          </div>
        ) : screen === 'home' ? (
          <HomeScreen
            nowShowing={nowShowing}
            upcoming={upcoming}
            alerts={alerts}
            source={catalogSource}
            onSelectMovie={(movie) => {
              setSelectedMovie(movie);
              setScreen('movie');
              window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior });
            }}
          />
        ) : screen === 'movie' && selectedMovie ? (
          <MovieDetailScreen
            movie={selectedMovie}
            onBack={resetHome}
            onSetAlert={() => {
              setScreen('configure');
              window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior });
            }}
          />
        ) : screen === 'configure' && selectedMovie ? (
          <AlertFlowScreen
            movie={selectedMovie}
            allTheatres={theatres}
            likedTheatreIds={likedTheatreIds}
            onToggleLikeTheatre={handleToggleLikeTheatre}
            onCancel={() => {
              setScreen('movie');
              window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior });
            }}
            onConfirm={handleConfirmAlert}
          />
        ) : null}
      </main>

      {/* Modals */}
      <WishlistDrawer
        open={wishlistOpen}
        theatres={theatres}
        likedIds={likedTheatreIds}
        onToggleLike={handleToggleLikeTheatre}
        onClose={() => setWishlistOpen(false)}
      />
      <AlertsDrawer
        open={alertsOpen}
        alerts={alerts}
        onClose={() => setAlertsOpen(false)}
        onDelete={handleDeleteAlert}
      />
      <SettingsModal
        open={settingsOpen}
        settings={settings}
        lastCheckedAt={lastCheckedAt}
        onClose={() => setSettingsOpen(false)}
        onSave={handleSaveSettings}
      />

      {/* Minimal Toast */}
      {toast && (
        <div
          role="status"
          className="fixed bottom-5 left-1/2 z-50 flex w-[calc(100%-2rem)] max-w-sm -translate-x-1/2 items-center gap-2 rounded-2xl border border-[#E5A93B]/30 bg-[#171A22] px-4 py-3 text-[13px] font-medium text-[#F4F2EE] shadow-2xl"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-[#34D399]" />
          <span className="truncate">{toast}</span>
        </div>
      )}
    </div>
  );
}
