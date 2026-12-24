import { useState } from 'react';
import { Check, Send, X } from 'lucide-react';
import type { AppSettings } from '../types';
import { dispatchTestNotification } from '../lib/notify';

interface SettingsModalProps {
  open: boolean;
  settings: AppSettings;
  lastCheckedAt: string | null;
  onClose: () => void;
  onSave: (next: AppSettings) => void;
}

export function SettingsModal({
  open,
  settings,
  lastCheckedAt,
  onClose,
  onSave,
}: SettingsModalProps) {
  const [draft, setDraft] = useState<AppSettings>(settings);
  const [testing, setTesting] = useState(false);
  const [testStatus, setTestStatus] = useState<string>('');

  if (!open) return null;

  const requestBrowserPermission = async (enabled: boolean) => {
    if (!enabled) {
      setDraft((d) => ({
        ...d,
        notifications: { ...d.notifications, browserNotifications: false },
      }));
      return;
    }
    if (typeof Notification === 'undefined') {
      setTestStatus('Browser notifications are not supported here.');
      return;
    }
    const perm = await Notification.requestPermission();
    setDraft((d) => ({
      ...d,
      notifications: {
        ...d.notifications,
        browserNotifications: perm === 'granted',
      },
    }));
  };

  const handleSave = () => {
    onSave(draft);
    onClose();
  };

  const handleTest = async () => {
    setTesting(true);
    setTestStatus('');
    onSave(draft);
    const results = await dispatchTestNotification(draft.notifications);
    setTesting(false);
    if (results.length === 0) {
      setTestStatus('Enter an ntfy topic, Telegram credentials, or enable browser notifications.');
      return;
    }
    setTestStatus(
      results
        .map((r) => `${r.channel}: ${r.ok ? 'Sent' : r.detail}`)
        .join(' · ')
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 backdrop-blur-xs sm:items-center sm:p-4"
      onClick={onClose}
    >
      <div
        className="safe-bottom flex max-h-[88dvh] w-full max-w-md flex-col overflow-hidden rounded-t-3xl border border-white/10 bg-[#111318] sm:rounded-3xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-white/[0.07] px-5 py-4">
          <h2 className="text-[16px] font-semibold text-[#F4F2EE]">
            Alerts & Notifications
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="rounded-full p-1.5 text-[#8B8C94] transition hover:bg-white/10 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-5 py-4 text-[13px]">
          {/* ntfy.sh */}
          <section className="space-y-2.5">
            <div>
              <h3 className="text-[12px] font-semibold uppercase tracking-[0.12em] text-[#E5A93B]">
                ntfy.sh (Simplest Mobile Push)
              </h3>
              <p className="mt-0.5 text-[12px] text-[#8B8C94]">
                Install the free ntfy app, subscribe to a private topic name, and enter it below.
              </p>
            </div>
            <input
              type="text"
              placeholder="e.g. cinema-hyd-9x4k2"
              value={draft.notifications.ntfyTopic}
              onChange={(e) =>
                setDraft((d) => ({
                  ...d,
                  notifications: { ...d.notifications, ntfyTopic: e.target.value },
                }))
              }
              className="w-full rounded-xl border border-white/10 bg-[#181B23] px-3.5 py-2.5 text-[14px] text-white placeholder:text-white/30 focus:border-[#E5A93B]/60 focus:outline-none"
            />
          </section>

          {/* Telegram */}
          <section className="space-y-2.5 border-t border-white/[0.07] pt-5">
            <div>
              <h3 className="text-[12px] font-semibold uppercase tracking-[0.12em] text-[#E5A93B]">
                Telegram Bot (Optional)
              </h3>
              <p className="mt-0.5 text-[12px] text-[#8B8C94]">
                Also add these as GitHub Secrets (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID) for background alerts.
              </p>
            </div>
            <input
              type="password"
              placeholder="Bot Token"
              value={draft.notifications.telegramBotToken}
              onChange={(e) =>
                setDraft((d) => ({
                  ...d,
                  notifications: {
                    ...d.notifications,
                    telegramBotToken: e.target.value,
                  },
                }))
              }
              className="w-full rounded-xl border border-white/10 bg-[#181B23] px-3.5 py-2.5 text-[14px] text-white placeholder:text-white/30 focus:border-[#E5A93B]/60 focus:outline-none"
            />
            <input
              type="text"
              placeholder="Chat ID"
              value={draft.notifications.telegramChatId}
              onChange={(e) =>
                setDraft((d) => ({
                  ...d,
                  notifications: {
                    ...d.notifications,
                    telegramChatId: e.target.value,
                  },
                }))
              }
              className="w-full rounded-xl border border-white/10 bg-[#181B23] px-3.5 py-2.5 text-[14px] text-white placeholder:text-white/30 focus:border-[#E5A93B]/60 focus:outline-none"
            />
          </section>

          {/* Browser notifications */}
          <section className="flex items-center justify-between border-t border-white/[0.07] pt-5">
            <span className="text-[14px] text-[#D8D6D0]">Browser notifications</span>
            <input
              type="checkbox"
              className="cinema-checkbox"
              checked={draft.notifications.browserNotifications}
              onChange={(e) => requestBrowserPermission(e.target.checked)}
            />
          </section>

          {/* GitHub Actions Sync */}
          <section className="space-y-2.5 border-t border-white/[0.07] pt-5">
            <div className="flex items-center justify-between">
              <h3 className="text-[12px] font-semibold uppercase tracking-[0.12em] text-[#E5A93B]">
                GitHub Actions Sync
              </h3>
              <input
                type="checkbox"
                className="cinema-checkbox"
                checked={draft.githubSync.enabled}
                onChange={(e) =>
                  setDraft((d) => ({
                    ...d,
                    githubSync: { ...d.githubSync, enabled: e.target.checked },
                  }))
                }
              />
            </div>
            <p className="text-[12px] text-[#8B8C94]">
              Syncs saved alerts to <code className="text-white/70">public/data/alerts.json</code> so the free scheduled workflow monitors 24/7.
            </p>
            {draft.githubSync.enabled && (
              <div className="space-y-2 pt-1">
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="text"
                    placeholder="GitHub Owner"
                    value={draft.githubSync.owner}
                    onChange={(e) =>
                      setDraft((d) => ({
                        ...d,
                        githubSync: { ...d.githubSync, owner: e.target.value },
                      }))
                    }
                    className="rounded-xl border border-white/10 bg-[#181B23] px-3 py-2 text-[13px] text-white placeholder:text-white/30 focus:border-[#E5A93B]/60 focus:outline-none"
                  />
                  <input
                    type="text"
                    placeholder="Repo Name"
                    value={draft.githubSync.repo}
                    onChange={(e) =>
                      setDraft((d) => ({
                        ...d,
                        githubSync: { ...d.githubSync, repo: e.target.value },
                      }))
                    }
                    className="rounded-xl border border-white/10 bg-[#181B23] px-3 py-2 text-[13px] text-white placeholder:text-white/30 focus:border-[#E5A93B]/60 focus:outline-none"
                  />
                </div>
                <input
                  type="password"
                  placeholder="Fine-grained PAT (contents: write)"
                  value={draft.githubSync.token}
                  onChange={(e) =>
                    setDraft((d) => ({
                      ...d,
                      githubSync: { ...d.githubSync, token: e.target.value },
                    }))
                  }
                  className="w-full rounded-xl border border-white/10 bg-[#181B23] px-3.5 py-2 text-[13px] text-white placeholder:text-white/30 focus:border-[#E5A93B]/60 focus:outline-none"
                />
              </div>
            )}
          </section>

          {testStatus && (
            <p className="rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-2.5 text-[12px] text-[#D8D6D0]">
              {testStatus}
            </p>
          )}

          {lastCheckedAt && (
            <p className="text-[11px] text-[#7D7F87]">
              Last background check: {new Date(lastCheckedAt).toLocaleString('en-IN')}
            </p>
          )}
        </div>

        <div className="flex gap-2.5 border-t border-white/[0.07] px-5 py-4">
          <button
            type="button"
            onClick={handleTest}
            disabled={testing}
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-white/12 bg-[#181B23] px-4 py-3 text-[13px] font-medium text-[#F4F2EE] transition hover:bg-[#20242E] disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {testing ? 'Sending…' : 'Send Test Alert'}
          </button>
          <button
            type="button"
            onClick={handleSave}
            className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#E5A93B] px-4 py-3 text-[13px] font-semibold text-[#0B0C0F] transition hover:bg-[#EEB652]"
          >
            <Check className="h-4 w-4" />
            Save
          </button>
        </div>
      </div>
    </div>
  );
}
