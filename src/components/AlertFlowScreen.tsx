import { useMemo, useState } from 'react';
import { AlertCircle, ArrowLeft, BellRing, Check } from 'lucide-react';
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
  onCancel: () => void;
  onConfirm: (selection: {
    language: string;
    format: string;
    date: string;
    theatres: AlertTheatreSelection[];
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

export function AlertFlowScreen({
  movie,
  allTheatres,
  onCancel,
  onConfirm,
}: AlertFlowScreenProps) {
  const [step, setStep] = useState(1);
  const [language, setLanguage] = useState<string>('');
  const [format, setFormat] = useState<string>('');
  const [date, setDate] = useState<string>('');
  const [selectedTheatreIds, setSelectedTheatreIds] = useState<string[]>([]);
  const [validationError, setValidationError] = useState<string>('');

  // Exact BMS-style per-language formats (never invent fake hardcoded formats)
  const availableFormats = useMemo(() => {
    if (language && movie.formatsByLanguage?.[language]) {
      return movie.formatsByLanguage[language];
    }
    return movie.formats ?? [];
  }, [language, movie.formatsByLanguage, movie.formats]);

  const availableDates = useMemo(() => getAvailableDatesForMovie(movie), [movie]);

  // If live feed gives exact theatres per Language|Format, filter to those
  const movieTheatres = useMemo(() => {
    const lfKey = `${language}|${format}`;
    const exactIds = movie.theatresByLanguageFormat?.[lfKey];
    const targetIds = exactIds && exactIds.length > 0 ? exactIds : movie.theatres;
    const allowed = new Set(targetIds);
    const filtered = allTheatres.filter((t) => allowed.has(t.id));
    if (filtered.length > 0) return filtered;

    // Support dynamic theatre names/IDs returned by live Apify/SerpAPI feeds
    if (targetIds.length > 0) {
      return targetIds.map((id) => ({
        id,
        name: id,
        area: 'Hyderabad',
        formats: [],
      }));
    }
    return allTheatres;
  }, [language, format, movie.theatresByLanguageFormat, movie.theatres, allTheatres]);

  const selectedTheatres = useMemo<AlertTheatreSelection[]>(
    () =>
      selectedTheatreIds
        .map((id) => movieTheatres.find((t) => t.id === id))
        .filter((t): t is Theatre => Boolean(t))
        .map((t) => ({ id: t.id, name: t.name })),
    [selectedTheatreIds, movieTheatres]
  );

  const handleSelectLanguage = (lang: string) => {
    setLanguage(lang);
    setValidationError('');
    const nextFormats = movie.formatsByLanguage?.[lang] ?? movie.formats ?? [];
    if (format && !nextFormats.includes(format)) {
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

        {/* Step 2: Format Selection (strictly filtered for selected language) */}
        {step === 2 && (
          <div className="space-y-2.5">
            {availableFormats.length === 0 ? (
              <>
                <p className="mb-1 rounded-xl border border-white/[0.07] bg-[#13151B] px-3.5 py-2.5 text-[12px] leading-relaxed text-[#9B9CA4]">
                  Formats aren't announced yet for <strong className="text-white">{movie.title}</strong> ({language}). Select <strong className="text-white">Any Format</strong> to get notified as soon as any show opens.
                </p>
                {(() => {
                  const active = format === 'Any Format';
                  return (
                    <button
                      type="button"
                      onClick={() => {
                        setFormat('Any Format');
                        setSelectedTheatreIds([]);
                        setValidationError('');
                      }}
                      className={`flex w-full items-center justify-between rounded-2xl border px-4 py-4 text-left transition ${
                        active
                          ? 'border-[#E5A93B] bg-[#E5A93B]/12 text-white'
                          : 'border-white/[0.08] bg-[#13151B] text-[#D8D6D0] hover:border-white/20 hover:bg-[#191C24]'
                      }`}
                    >
                      <div>
                        <p className="text-[15px] font-medium">Any Format</p>
                        <p className="mt-0.5 text-[12px] text-[#8B8C94]">
                          Triggers on the first open format for this language
                        </p>
                      </div>
                      {active && <Check className="h-4.5 w-4.5 shrink-0 text-[#E5A93B]" />}
                    </button>
                  );
                })()}
              </>
            ) : (
              availableFormats.map((fmt) => {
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
                    className={`flex w-full items-center justify-between rounded-2xl border px-4 py-4 text-left text-[15px] font-medium transition ${
                      active
                        ? 'border-[#E5A93B] bg-[#E5A93B]/12 text-white'
                        : 'border-white/[0.08] bg-[#13151B] text-[#D8D6D0] hover:border-white/20 hover:bg-[#191C24]'
                    }`}
                  >
                    <span>{fmt}</span>
                    {active && <Check className="h-4.5 w-4.5 text-[#E5A93B]" />}
                  </button>
                );
              })
            )}
          </div>
        )}

        {/* Step 3: Date Selection */}
        {step === 3 && (
          <div className="space-y-2.5">
            {availableDates.map((d) => {
              const active = date === d;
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
                    <p className="text-[15px] font-medium">{formatWeekday(d)}</p>
                    <p className="text-[12px] text-[#8B8C94]">{formatShortDate(d)}</p>
                  </div>
                  {active && <Check className="h-4.5 w-4.5 text-[#E5A93B]" />}
                </button>
              );
            })}
          </div>
        )}

        {/* Step 4: Theatre Selection — strict vertical stack, name left, checkbox right */}
        {step === 4 && (
          <div>
            <div className="mb-3 flex items-center justify-between text-[13px]">
              <span className="text-[#9B9CA4]">Select 1 to 5 theatres</span>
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

            <div className="divide-y divide-white/[0.07] overflow-hidden rounded-2xl border border-white/[0.08] bg-[#13151B]">
              {movieTheatres.map((theatre) => {
                const checked = selectedTheatreIds.includes(theatre.id);
                const maxReached = !checked && selectedTheatreIds.length >= MAX_THEATRES;
                return (
                  <label
                    key={theatre.id}
                    className={`flex items-center justify-between gap-4 px-4 py-3.5 transition ${
                      maxReached
                        ? 'cursor-not-allowed opacity-50'
                        : 'cursor-pointer hover:bg-[#191C24]'
                    } ${checked ? 'bg-[#E5A93B]/[0.07]' : ''}`}
                  >
                    <span
                      className={`min-w-0 flex-1 text-[14px] leading-snug ${
                        checked ? 'font-medium text-white' : 'text-[#D8D6D0]'
                      }`}
                    >
                      {theatre.name}
                    </span>
                    <input
                      type="checkbox"
                      className="cinema-checkbox"
                      checked={checked}
                      disabled={maxReached}
                      onChange={() => toggleTheatre(theatre.id)}
                      aria-label={theatre.name}
                    />
                  </label>
                );
              })}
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
