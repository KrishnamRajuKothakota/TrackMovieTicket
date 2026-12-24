import type { AlertRule, AlertsFilePayload, GitHubSyncSettings } from '../types';

const ALERTS_REPO_PATH = 'public/data/alerts.json';

function utf8ToBase64(str: string): string {
  const bytes = new TextEncoder().encode(str);
  let binary = '';
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

/**
 * Optional sync to the user's GitHub repository so GitHub Actions monitors
 * saved alerts 24/7 in the background while the phone is locked or offline.
 */
export async function syncAlertsToGitHub(
  sync: GitHubSyncSettings,
  alerts: AlertRule[]
): Promise<{ ok: boolean; detail: string }> {
  if (!sync.enabled || !sync.owner.trim() || !sync.repo.trim() || !sync.token.trim()) {
    return { ok: false, detail: 'GitHub sync not configured' };
  }

  const branch = sync.branch.trim() || 'main';
  const apiUrl = `https://api.github.com/repos/${encodeURIComponent(
    sync.owner.trim()
  )}/${encodeURIComponent(sync.repo.trim())}/contents/${ALERTS_REPO_PATH}`;

  const headers = {
    Authorization: `Bearer ${sync.token.trim()}`,
    Accept: 'application/vnd.github+json',
    'Content-Type': 'application/json',
  };

  try {
    let sha: string | undefined;
    const getRes = await fetch(`${apiUrl}?ref=${encodeURIComponent(branch)}`, { headers });
    if (getRes.ok) {
      const existing = (await getRes.json()) as { sha?: string };
      sha = existing.sha;
    } else if (getRes.status !== 404) {
      return { ok: false, detail: `Read failed (HTTP ${getRes.status})` };
    }

    const payload: AlertsFilePayload = {
      version: 1,
      city: 'Hyderabad',
      lastCheckedAt: null,
      lastCheckSummary: 'Updated from Cinema app',
      alerts,
    };

    const putRes = await fetch(apiUrl, {
      method: 'PUT',
      headers,
      body: JSON.stringify({
        message: 'chore(alerts): update Cinema Hyderabad alert rules',
        content: utf8ToBase64(JSON.stringify(payload, null, 2) + '\n'),
        branch,
        ...(sha ? { sha } : {}),
      }),
    });

    if (!putRes.ok) {
      return { ok: false, detail: `Sync failed (HTTP ${putRes.status})` };
    }
    return { ok: true, detail: 'Synced to GitHub Actions' };
  } catch (err) {
    return {
      ok: false,
      detail: err instanceof Error ? err.message : 'Network error',
    };
  }
}
