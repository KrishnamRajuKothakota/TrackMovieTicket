import type { AlertRule, AppSettings } from '../types';

const ALERTS_KEY = 'cinema_hyd_alerts_v1';
const SETTINGS_KEY = 'cinema_hyd_settings_v1';
const LIKED_THEATRES_KEY = 'cinema_hyd_liked_theatres_v1';

export function loadLikedTheatres(): string[] {
  try {
    const raw = localStorage.getItem(LIKED_THEATRES_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === 'string') : [];
  } catch {
    return [];
  }
}

export function saveLikedTheatres(ids: string[]): void {
  localStorage.setItem(LIKED_THEATRES_KEY, JSON.stringify(ids));
}

export const DEFAULT_SETTINGS: AppSettings = {
  notifications: {
    ntfyTopic: '',
    ntfyServer: 'https://ntfy.sh',
    telegramBotToken: '',
    telegramChatId: '',
    browserNotifications: false,
  },
  githubSync: {
    enabled: false,
    owner: '',
    repo: '',
    branch: 'main',
    token: '',
  },
};

export function loadLocalAlerts(): AlertRule[] {
  try {
    const raw = localStorage.getItem(ALERTS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveLocalAlerts(alerts: AlertRule[]): void {
  localStorage.setItem(ALERTS_KEY, JSON.stringify(alerts));
}

export function loadSettings(): AppSettings {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw) as Partial<AppSettings>;
    return {
      notifications: {
        ...DEFAULT_SETTINGS.notifications,
        ...(parsed.notifications ?? {}),
      },
      githubSync: {
        ...DEFAULT_SETTINGS.githubSync,
        ...(parsed.githubSync ?? {}),
      },
    };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

export function saveSettings(settings: AppSettings): void {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
}

/**
 * Exact notification payload format required by specification.
 */
export function formatAlertMessage(
  movieName: string,
  theatreName: string,
  date: string
): string {
  return [
    `Movie: ${movieName}`,
    `Theatre: ${theatreName}`,
    `Date: ${date}`,
    'Status: Tickets Open',
  ].join('\n');
}

export function createAlertId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID();
  }
  return `alert-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}
