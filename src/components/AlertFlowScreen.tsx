import { useMemo, useState } from 'react';
import { AlertCircle, ArrowLeft, BellRing, Check, Heart, Search } from 'lucide-react';
import type { AlertTheatreSelection, Movie, Theatre } from '../types';
import {
  formatFullDate,
  formatShortDate,
  formatWeekday,
  getAvailableDatesForMovie,
} from '../lib/dates';

interface AlertFlowScreenProps {
  movie: Movie;
  allTheatres: Theatre[];
  likedTheatreIds: string[];
  onToggleLikeTheatre: (theatreId: string) => void;
  onCancel: () => void;
  onConfirm: (selection: {
    language: string;
    format: string;
    date: string;
    theatres: AlertTheatreSelection[];
    specialScreensOnly: boolean;
  }) => void;
}

const TOTAL_STEPS = 5;
const MIN_THEATRES = 1;
const MAX_THEATRES = 5;

const STEP_LABELS: Record<number, string> = {
  1: 'Language Selection',
  2: 'Format Selection',
  3: 'Date Selection',
  4: 'Theatre Selection',
  5: 'Confirm Alert',
};

// Target premium formats users commonly wait for in Hyderabad cinemas
const PREMIUM_TARGET_FORMATS = [
  'HDR by Barco',
  'HDR',
  'Dolby Cinema 2D',
  'Dolby Cinema',
  'PCX',
  'PXL',
  'IMAX 2D',
  'IMAX 3D',
  '4DX',
  '4DX 3D',
  'EPIQ',
  'Dolby Atmos',
  '4K Laser',
  '2D',
  '3D',
  'Any Format',
];

export function AlertFlowScreen({
  movie,
  allTheatres,
  likedTheatreIds,
  onToggleLikeTheatre,
  onCancel,
  onConfirm,
}: AlertFlowScreenProps) {
  const [step, setStep] = useState(1);
  const [language, setLanguage] = useState<string>('');
  const [format, setFormat] = useState<string>('');
  const [date, setDate] = useState<string>('');
  const [selectedTheatreIds, setSelectedTheatreIds] = useState<string[]>([]);
  const [specialScreensOnly, setSpecialScreensOnly] = useState<boolean>(false);
  const [theatreQuery, setTheatreQuery] = useState<string>('');
  const [validationError, setValidationError] = useState<string>('');

  // Exact live formats for the selected language (shown first, zero faking)
  const liveFormats = useMemo(() => {
    if (language && movie.formatsByLanguage?.[language]) {
      return movie.formatsByLanguage[language];
    }
    return movie.formats ?? [];
  }, [language, movie.formatsByLanguage, movie.formats]);

  // Premium formats not yet listed on District so user can still set an alert for HDR by Barco, PCX, Dolby Cinema 2D, PXL, IMAX, etc.
  const extraTargetFormats = useMemo(() => {
    const liveLower = new Set(liveFormats.map((f) => f.toLowerCase()));
    return PREMIUM_TARGET_FORMATS.filter((f) => !liveLower.has(f.toLowerCase()));
  }, [liveFormats]);

  const availableDates = useMemo(() => getAvailableDatesForMovie(movie), [movie]);
  const openDatesSet = useMemo(() => new Set(movie.availableDates ?? []), [movie.availableDates]);

  // Set of theatre IDs currently known to screen this movie (or this exact Language+Format)
  const screeningTheatreIds = useMemo(() => {
    const lfKey = `${language}|${format}`;
    const exactIds = movie.theatresByLanguageFormat?.[lfKey];
    if (exactIds && exactIds.length > 0) return new Set(exactIds);
    return new Set(movie.theatres ?? []);
  }, [language, format, movie.theatresByLanguageFormat, movie.theatres]);

  // ALWAYS show ALL Hyderabad theatres (never restricted to just a few!)
  // Sort priority:
  //   1. Liked & currently screening this movie/format (very top!)
  //   2. Other liked theatres
  //   3. Unliked theatres currently screening this movie/format
  //   4. All remaining Hyderabad theatres
  const orderedTheatres = useMemo(() => {
    const mergedMap = new Map<string, Theatre>();
    for (const t of allTheatres) mergedMap.set(t.id, t);
    for (const id of movie.theatres ?? []) {
      if (!mergedMap.has(id)) {
        mergedMap.set(id, { id, name: id, area: 'Hyderabad', formats: [] });
      }
    }

    const likedSet = new Set(likedTheatreIds);
    const q = theatreQuery.trim().toLowerCase();

    const list = Array.from(mergedMap.values()).filter((t) =>
      !q ? true : t.name.toLowerCase().includes(q) || t.area.toLowerCase().includes(q)
    );

    const rank = (t: Theatre) => {
      const liked = likedSet.has(t.id);
      const screening = screeningTheatreIds.has(t.id);
      if (liked && screening) return 0;
      if (liked) return 1;
      if (screening) return 2;
      return 3;
    };

    return list.sort((a, b) => {
      const ra = rank(a);
      const rb = rank(b);
      if (ra !== rb) return ra - rb;
      return a.name.localeCompare(b.name);
    });
  }, [allTheatres, movie.theatres, likedTheatreIds, screeningTheatreIds, theatreQuery]);

  const allTheatresById = useMemo(() => {
    const map = new Map<string, Theatre>();
    for (const t of allTheatres) map.set(t.id, t);
    for (const t of orderedTheatres) if (!map.has(t.id)) map.set(t.id, t);
    return map;
  }, [allTheatres, orderedTheatres]);

  const selectedTheatres = useMemo<AlertTheatreSelection[]>(
    () =>
      selectedTheatreIds
        .map((id) => allTheatresById.get(id))
        .filter((t): t is Theatre => Boolean(t))
        .map((t) => ({ id: t.id, name: t.name })),
    [selectedTheatreIds, allTheatresById]
  );

  const toggleLikeTheatre = (theatreId: string) => {
    onToggleLikeTheatre(theatreId);
  };

  const handleSelectLanguage = (lang: string) => {
    setLanguage(lang);
    setValidationError('');
    const nextLive = movie.formatsByLanguage?.[lang] ?? movie.formats ?? [];
    if (
      format &&
      !nextLive.includes(format) &&
      !PREMIUM_TARGET_FORMATS.includes(format)
    ) {
      setFormat('');
      setSelectedTheatreIds([]);
    }
  };

  const toggleTheatre = (theatreId: string) => {
    setValidationError('');
    setSelectedTheatreIds((prev) => {
      if (prev.includes(theatreId)) {
        return prev.filter((id) => id !== theatreId);
      }
      if (prev.length >= MAX_THEATRES) {
        setValidationError(`You can select a maximum of ${MAX_THEATRES} theatres.`);
        return prev;
      }
      return [...prev, theatreId];
    });
  };

  const handleBack = () => {
    setValidationError('');
    if (step === 1) {
      onCancel();
    } else {
      setStep((s) => s - 1);
    }
  };

  const handleNext = () => {
    setValidationError('');
    if (step === 1) {
      if (!language) {
        setValidationError('Select one language to continue.');
        return;
      }
      setStep(2);
      return;
    }
    if (step === 2) {
      if (!format) {
        setValidationError('Select one format to continue.');
        return;
      }
      setStep(3);
      return;
    }
    if (step === 3) {
      if (!date) {
        setValidationError('Select one date to continue.');
        return;
      }
      setStep(4);
      return;
    }
    if (step === 4) {
      if (selectedTheatreIds.length < MIN_THEATRES) {
        setValidationError(`Select at least ${MIN_THEATRES} theatre to continue.`);
        return;
      }
      if (selectedTheatreIds.length > MAX_THEATRES) {
        setValidationError(`You can select at most ${MAX_THEATRES} theatres.`);
        return;
      }
      setStep(5);
      return;
    }
    if (step === 5) {
      if (
        !language ||
        !format ||
        !date ||
        selectedTheatres.length < MIN_THEATRES ||
        selectedTheatres.length > MAX_THEATRES
      ) {
        setValidationError('Please complete all steps before activating the alert.');
        return;
      }
      onConfirm({
        language,
        format,
        date,
        theatres: selectedTheatres,
        specialScreensOnly,
      });
    }
  };

  const canProceed =
    (step === 1 && Boolean(language)) ||
    (step === 2 && Boolean(format)) ||
    (step === 3 && Boolean(date)) ||
    (step === 4 &&
      selectedTheatreIds.length >= MIN_THEATRES &&
      selectedTheatreIds.length <= MAX_THEATRES) ||
    step === 5;

  const likedSet = useMemo(() => new Set(likedTheatreIds), [likedTheatreIds]);

  return (
    <div className="animate-view flex min-h-[calc(100dvh-96px)] flex-col">
      {/* Top progress header */}
      <div className="mb-6">
        <div className="mb-4 flex items-center justify-between">
          <button
            type="button"
            onClick={handleBack}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.08] bg-[#13151B] px-3 py-1.5 text-[13px] font-medium text-[#C8C6C0] transition hover:border-white/20 hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            {step === 1 ? 'Movie' : 'Back'}
          </button>

          <span className="text-[12px] font-medium text-[#8B8C94]">
            Step {step} of {TOTAL_STEPS}
          </span>
        </div>

        <div className="grid grid-cols-5 gap-1.5">
          {[1, 2, 3, 4, 5].map((idx) => (
            <div
              key={idx}
              className={`h-1 rounded-full transition-colors duration-200 ${
                idx <= step ? 'bg-[#E5A93B]' : 'bg-white/10'
              }`}
            />
          ))}
        </div>

        <p className="mt-4 truncate text-[12px] font-medium text-[#9B9CA4]">
          {movie.title}
          {step >= 2 && language ? ` · ${language}` : ''}
          {step >= 3 && format ? ` · ${format}` : ''}
        </p>
        <h2 className="mt-0.5 text-[22px] font-semibold tracking-tight text-[#F4F2EE]">
          {STEP_LABELS[step]}
        </h2>
      </div>

      {/* Step Content */}
      <div className="flex-1">
        {/* Step 1: Language Selection */}
        {step === 1 && (
          <div className="space-y-2.5">
            {movie.languages.map((lang) => {
              const active = language === lang;
              const langFormats = movie.formatsByLanguage?.[lang];
              return (
                <button
                  key={lang}
                  type="button"
                  onClick={() => handleSelectLanguage(lang)}
                  className={`flex w-full items-center justify-between rounded-2xl border px-4 py-4 text-left transition ${
                    active
                      ? 'border-[#E5A93B] bg-[#E5A93B]/12 text-white'
                      : 'border-white/[0.08] bg-[#13151B] text-[#D8D6D0] hover:border-white/20 hover:bg-[#191C24]'
                  }`}
                >
                  <div className="min-w-0 pr-2">
                    <p className="text-[15px] font-medium">{lang}</p>
                    {langFormats && langFormats.length > 0 && (
                      <p className="mt-0.5 truncate text-[12px] text-[#8B8C94]">
                        {langFormats.join(' · ')}
                      </p>
                    )}
                  </div>
                  {active && <Check className="h-4.5 w-4.5 shrink-0 text-[#E5A93B]" />}
                </button>
              );
            })}
          </div>
        )}

        {/* Step 2: Format Selection (live formats first + premium target formats to wait for) */}
        {step === 2 && (
          <div className="space-y-5">
            {liveFormats.length > 0 && (
              <div>
                <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#34D399]">
                  Currently listed for {language}
                </p>
                <div className="space-y-2">
                  {liveFormats.map((fmt) => {
                    const active = format === fmt;
                    return (
                      <button
                        key={fmt}
                        type="button"
                        onClick={() => {
                          setFormat(fmt);
                          setSelectedTheatreIds([]);
                          setValidationError('');
                        }}
                        className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3.5 text-left text-[15px] font-medium transition ${
                          active
                            ? 'border-[#E5A93B] bg-[#E5A93B]/12 text-white'
                            : 'border-white/[0.08] bg-[#13151B] text-[#D8D6D0] hover:border-white/20 hover:bg-[#191C24]'
                        }`}
                      >
                        <span>{fmt}</span>
                        {active && <Check className="h-4.5 w-4.5 text-[#E5A93B]" />}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <div>
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-[#9B9CA4]">
                {liveFormats.length > 0
                  ? 'Watch for another format (not open yet)'
                  : `Target format to alert for (${language})`}
              </p>
              <div className="space-y-2">
                {extraTargetFormats.map((fmt) => {
                  const active = format === fmt;
                  return (
                    <button
                      key={fmt}
                      type="button"
                      onClick={() => {
                        setFormat(fmt);
                        setSelectedTheatreIds([]);
                        setValidationError('');
                      }}
                      className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3.5 text-left text-[15px] font-medium transition ${
                        active
                          ? 'border-[#E5A93B] bg-[#E5A93B]/12 text-white'
                          : 'border-white/[0.08] bg-[#13151B] text-[#D8D6D0] hover:border-white/20 hover:bg-[#191C24]'
                      }`}
                    >
                      <span>{fmt}</span>
                      {active && <Check className="h-4.5 w-4.5 text-[#E5A93B]" />}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {/* Step 3: Date Selection (Today through +15 days so unopened future dates can be tracked) */}
        {step === 3 && (
          <div className="space-y-2.5">
            <p className="mb-1 text-[12px] text-[#8B8C94]">
              Track any date up to 15 days ahead — including days not open yet.
            </p>
            {availableDates.map((d) => {
              const active = date === d;
              const isOpenNow = openDatesSet.has(d);
              return (
                <button
                  key={d}
                  type="button"
                  onClick={() => {
                    setDate(d);
                    setValidationError('');
                  }}
                  className={`flex w-full items-center justify-between rounded-2xl border px-4 py-3.5 text-left transition ${
                    active
                      ? 'border-[#E5A93B] bg-[#E5A93B]/12 text-white'
                      : 'border-white/[0.08] bg-[#13151B] text-[#D8D6D0] hover:border-white/20 hover:bg-[#191C24]'
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-[15px] font-medium">{formatWeekday(d)}</p>
                      {openDatesSet.size > 0 && (
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] ${
                            isOpenNow
                              ? 'bg-[#34D399]/15 text-[#34D399]'
                              : 'bg-white/[0.06] text-[#8B8C94]'
                          }`}
                        >
                          {isOpenNow ? 'Open' : 'Not open yet'}
                        </span>
                      )}
                    </div>
                    <p className="text-[12px] text-[#8B8C94]">{formatShortDate(d)}</p>
                  </div>
                  {active && <Check className="h-4.5 w-4.5 text-[#E5A93B]" />}
                </button>
              );
            })}
          </div>
        )}

        {/* Step 4: Full Hyderabad Theatre List + Heart Like Sorting */}
        {step === 4 && (
          <div>
            <div className="mb-3 flex items-center justify-between text-[13px]">
              <span className="text-[#9B9CA4]">
                {orderedTheatres.length} theatres · Select 1 to 5
              </span>
              <span
                className={`font-semibold tabular-nums ${
                  selectedTheatreIds.length === MAX_THEATRES
                    ? 'text-[#E5A93B]'
                    : selectedTheatreIds.length >= MIN_THEATRES
                    ? 'text-[#34D399]'
                    : 'text-[#8B8C94]'
                }`}
              >
                {selectedTheatreIds.length} / {MAX_THEATRES} selected
              </span>
            </div>

            {/* Quick filter */}
            <div className="relative mb-3">
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#7D7F87]" />
              <input
                type="text"
                value={theatreQuery}
                onChange={(e) => setTheatreQuery(e.target.value)}
                placeholder="Search Hyderabad theatres..."
                className="w-full rounded-xl border border-white/[0.08] bg-[#13151B] py-2.5 pl-10 pr-3.5 text-[14px] text-white placeholder:text-[#6E7079] focus:border-[#E5A93B]/60 focus:outline-none"
              />
            </div>

            <div className="divide-y divide-white/[0.07] overflow-hidden rounded-2xl border border-white/[0.08] bg-[#13151B]">
              {orderedTheatres.map((theatre) => {
                const checked = selectedTheatreIds.includes(theatre.id);
                const liked = likedSet.has(theatre.id);
                const screening = screeningTheatreIds.has(theatre.id);
                const maxReached = !checked && selectedTheatreIds.length >= MAX_THEATRES;
                return (
                  <div
                    key={theatre.id}
                    className={`flex items-center justify-between gap-3 px-3.5 py-3 transition ${
                      checked
                        ? 'bg-[#E5A93B]/[0.08]'
                        : liked && screening
                        ? 'bg-[#E5A93B]/[0.03]'
                        : 'hover:bg-[#191C24]'
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => toggleLikeTheatre(theatre.id)}
                      aria-label={liked ? `Unlike ${theatre.name}` : `Like ${theatre.name}`}
                      className="shrink-0 rounded-full p-1.5 transition hover:bg-white/10"
                    >
                      <Heart
                        className={`h-4 w-4 transition ${
                          liked
                            ? 'fill-[#E5A93B] text-[#E5A93B]'
                            : 'text-[#6E7079] hover:text-[#D8D6D0]'
                        }`}
                      />
                    </button>

                    <label
                      className={`flex min-w-0 flex-1 items-center justify-between gap-3 ${
                        maxReached ? 'cursor-not-allowed opacity-50' : 'cursor-pointer'
                      }`}
                    >
                      <div className="min-w-0 flex-1">
                        <p
                          className={`truncate text-[14px] leading-snug ${
                            checked ? 'font-medium text-white' : 'text-[#D8D6D0]'
                          }`}
                        >
                          {theatre.name}
                        </p>
                        {(screening || liked) && (
                          <p className="mt-0.5 flex items-center gap-1.5 text-[11px]">
                            {liked && (
                              <span className="font-medium text-[#E5A93B]">Liked</span>
                            )}
                            {liked && screening && <span className="text-white/25">·</span>}
                            {screening && (
                              <span className="text-[#34D399]">Screening</span>
                            )}
                          </p>
                        )}
                      </div>
                      <input
                        type="checkbox"
                        className="cinema-checkbox"
                        checked={checked}
                        disabled={maxReached}
                        onChange={() => toggleTheatre(theatre.id)}
                        aria-label={theatre.name}
                      />
                    </label>
                  </div>
                );
              })}

              {orderedTheatres.length === 0 && (
                <p className="px-4 py-6 text-center text-[13px] text-[#8B8C94]">
                  No theatres match "{theatreQuery}".
                </p>
              )}
            </div>
          </div>
        )}

        {/* Step 5: Confirm Alert */}
        {step === 5 && (
          <div className="space-y-4">
            <div className="divide-y divide-white/[0.07] rounded-2xl border border-white/[0.08] bg-[#13151B]">
              <div className="flex items-center justify-between px-4 py-3.5 text-[14px]">
                <span className="text-[#8B8C94]">Movie</span>
                <span className="max-w-[65%] truncate font-medium text-white">
                  {movie.title}
                </span>
              </div>
              <div className="flex items-center justify-between px-4 py-3.5 text-[14px]">
                <span className="text-[#8B8C94]">Language</span>
                <span className="font-medium text-white">{language}</span>
              </div>
              <div className="flex items-center justify-between px-4 py-3.5 text-[14px]">
                <span className="text-[#8B8C94]">Format</span>
                <span className="font-medium text-white">{format}</span>
              </div>
              <div className="flex items-center justify-between px-4 py-3.5 text-[14px]">
                <span className="text-[#8B8C94]">Date</span>
                <span className="font-medium text-white">{formatFullDate(date)}</span>
              </div>
              <div className="px-4 py-3.5">
                <p className="text-[14px] text-[#8B8C94]">
                  Theatres ({selectedTheatres.length})
                </p>
                <ul className="mt-2 space-y-1.5">
                  {selectedTheatres.map((t) => (
                    <li key={t.id} className="text-[14px] font-medium text-white">
                      {t.name}
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            {/* Special Screens Only switch */}
            <div className="flex items-start justify-between gap-4 rounded-2xl border border-white/[0.08] bg-[#13151B] p-4">
              <div className="min-w-0">
                <p className="text-[14px] font-semibold text-white">
                  Special screens only
                </p>
                <p className="mt-1 text-[12px] leading-relaxed text-[#8B8C94]">
                  Notify only for HDR by BARCO (case-insensitive), DOLBY CINEMA (exact uppercase), PCX, PXL, LUXE, VIP, IMAX, 4DX, EPIQ, or ICE. Ignores Barco Flagship, Laser Dolby, Dolby Digital, and normal screens.
                </p>
              </div>
              <button
                type="button"
                role="switch"
                aria-checked={specialScreensOnly}
                aria-label="Special screens only"
                onClick={() => setSpecialScreensOnly((v) => !v)}
                className={`relative mt-0.5 inline-flex h-7 w-12 shrink-0 cursor-pointer items-center rounded-full border transition-colors ${
                  specialScreensOnly
                    ? 'border-[#E5A93B] bg-[#E5A93B]'
                    : 'border-white/15 bg-white/10'
                }`}
              >
                <span
                  className={`inline-block h-5 w-5 transform rounded-full bg-[#0B0C0F] shadow transition-transform ${
                    specialScreensOnly ? 'translate-x-6' : 'translate-x-1'
                  }`}
                />
              </button>
            </div>

            <p className="px-1 text-[12px] leading-relaxed text-[#7D7F87]">
              Triggers only when booking transitions from unavailable / coming soon to open for this exact combination. Separate alert per theatre.
            </p>
          </div>
        )}
      </div>

      {/* Inline Validation Message */}
      {validationError && (
        <div
          role="alert"
          className="mt-4 flex items-center gap-2 rounded-xl border border-red-400/25 bg-red-500/10 px-3.5 py-2.5 text-[13px] text-red-200"
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{validationError}</span>
        </div>
      )}

      {/* Sticky bottom action button */}
      <div className="safe-bottom sticky bottom-0 mt-6 bg-gradient-to-t from-[#0B0C0F] via-[#0B0C0F] to-transparent pt-4">
        <button
          type="button"
          onClick={handleNext}
          className={`flex w-full items-center justify-center gap-2 rounded-2xl px-5 py-4 text-[15px] font-semibold transition active:scale-[0.99] ${
            canProceed
              ? 'bg-[#E5A93B] text-[#0B0C0F] shadow-lg shadow-[#E5A93B]/20 hover:bg-[#EEB652]'
              : 'bg-white/10 text-white/45'
          }`}
        >
          {step === 5 ? (
            <>
              <BellRing className="h-4.5 w-4.5" />
              Alert Me
            </>
          ) : (
            'Continue'
          )}
        </button>
      </div>
    </div>
  );
}
