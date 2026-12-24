export type MovieStatus = 'now_showing' | 'upcoming';

export type BookingState = 'unavailable' | 'hidden' | 'coming_soon' | 'open';

export interface Movie {
  id: string;
  title: string;
  status: MovieStatus;
  releaseDate: string; // YYYY-MM-DD
  dayOffset?: number;
  languages: string[];
  formats: string[]; // Union of all real formats across languages (empty if unknown)
  formatsByLanguage?: Record<string, string[]>; // Exact BMS-style mapping: language -> formats[]
  theatresByLanguageFormat?: Record<string, string[]>; // Optional "Language|Format" -> theatre IDs[]
  formatSource?: 'live' | 'verified' | 'tmdb_only';
  duration?: string;
  certificate?: string;
  posterUrl: string | null;
  accent?: string;
  bmsQuery?: string;
  bmsUrl?: string;
  districtUrl?: string;
  districtQuery?: string;
  theatres: string[]; // Theatre IDs
  availableDates?: string[]; // Optional explicit YYYY-MM-DD list from live feed
}

export interface MovieCatalog {
  city: string;
  updatedAt: string;
  source: 'live_apify' | 'live_serpapi' | 'live_feed' | 'tmdb' | 'verified_hyderabad' | 'hybrid' | string;
  note?: string;
  movies: Movie[];
}

export interface Theatre {
  id: string;
  name: string;
  area: string;
  formats: string[];
}

export interface TheatreCatalog {
  city: string;
  updatedAt: string;
  source: string;
  theatres: Theatre[];
}

export interface AlertTheatreSelection {
  id: string;
  name: string;
}

export interface AlertRule {
  id: string;
  movieId: string;
  movieTitle: string;
  language: string;
  format: string;
  date: string; // YYYY-MM-DD
  theatres: AlertTheatreSelection[]; // Min 1, Max 5
  theatreStates: Record<string, BookingState>;
  notifiedTheatres: string[];
  specialScreensOnly?: boolean;
  status: 'monitoring' | 'triggered';
  createdAt: string;
  triggeredAt?: string | null;
  bmsUrl?: string;
  districtUrl?: string;
}

export interface AlertsFilePayload {
  version: number;
  city: string;
  lastCheckedAt: string | null;
  lastCheckSummary: string | null;
  alerts: AlertRule[];
}

export interface NotificationSettings {
  ntfyTopic: string;
  ntfyServer: string;
  telegramBotToken: string;
  telegramChatId: string;
  browserNotifications: boolean;
}

export interface GitHubSyncSettings {
  enabled: boolean;
  owner: string;
  repo: string;
  branch: string;
  token: string;
}

export interface AppSettings {
  notifications: NotificationSettings;
  githubSync: GitHubSyncSettings;
}

export type Screen = 'home' | 'movie' | 'configure';
