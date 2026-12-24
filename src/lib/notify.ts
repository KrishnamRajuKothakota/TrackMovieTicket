import type { NotificationSettings } from '../types';
import { formatAlertMessage } from './storage';

export interface NotificationResult {
  channel: string;
  ok: boolean;
  detail: string;
}

export async function sendNtfyNotification(
  server: string,
  topic: string,
  message: string
): Promise<NotificationResult> {
  const cleanServer = server.replace(/\/+$/, '');
  const cleanTopic = topic.trim().replace(/^\/+/, '');
  if (!cleanTopic) {
    return { channel: 'ntfy', ok: false, detail: 'Topic name is empty' };
  }

  try {
    const res = await fetch(`${cleanServer}/${encodeURIComponent(cleanTopic)}`, {
      method: 'POST',
      headers: {
        Title: 'Cinema — Tickets Open',
        Priority: 'high',
        Tags: 'ticket,clapper',
      },
      body: message,
    });
    if (!res.ok) {
      return { channel: 'ntfy', ok: false, detail: `HTTP ${res.status}` };
    }
    return { channel: 'ntfy', ok: true, detail: `Sent to ${cleanTopic}` };
  } catch (err) {
    return {
      channel: 'ntfy',
      ok: false,
      detail: err instanceof Error ? err.message : 'Network error',
    };
  }
}

export async function sendTelegramNotification(
  botToken: string,
  chatId: string,
  message: string
): Promise<NotificationResult> {
  if (!botToken.trim() || !chatId.trim()) {
    return { channel: 'telegram', ok: false, detail: 'Bot token or chat ID missing' };
  }

  try {
    const res = await fetch(
      `https://api.telegram.org/bot${encodeURIComponent(botToken.trim())}/sendMessage`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chat_id: chatId.trim(),
          text: message,
        }),
      }
    );
    if (!res.ok) {
      return { channel: 'telegram', ok: false, detail: `HTTP ${res.status}` };
    }
    return { channel: 'telegram', ok: true, detail: 'Sent via Telegram' };
  } catch (err) {
    return {
      channel: 'telegram',
      ok: false,
      detail: err instanceof Error ? err.message : 'Network error',
    };
  }
}

export function sendBrowserNotification(message: string): NotificationResult {
  if (typeof Notification === 'undefined') {
    return { channel: 'browser', ok: false, detail: 'Not supported on this browser' };
  }
  if (Notification.permission !== 'granted') {
    return { channel: 'browser', ok: false, detail: 'Permission not granted' };
  }
  try {
    new Notification('Cinema — Tickets Open', {
      body: message,
      icon: './icon.svg',
    });
    return { channel: 'browser', ok: true, detail: 'Displayed locally' };
  } catch (err) {
    return {
      channel: 'browser',
      ok: false,
      detail: err instanceof Error ? err.message : 'Failed',
    };
  }
}

export async function dispatchTestNotification(
  settings: NotificationSettings,
  sampleMovie = 'Golkonda Echoes',
  sampleTheatre = 'AMB Cinemas: Gachibowli',
  sampleDate = new Date().toISOString().slice(0, 10)
): Promise<NotificationResult[]> {
  const message = formatAlertMessage(sampleMovie, sampleTheatre, sampleDate);
  const results: NotificationResult[] = [];

  if (settings.ntfyTopic.trim()) {
    results.push(await sendNtfyNotification(settings.ntfyServer, settings.ntfyTopic, message));
  }
  if (settings.telegramBotToken.trim() && settings.telegramChatId.trim()) {
    results.push(
      await sendTelegramNotification(
        settings.telegramBotToken,
        settings.telegramChatId,
        message
      )
    );
  }
  if (settings.browserNotifications) {
    results.push(sendBrowserNotification(message));
  }

  return results;
}
