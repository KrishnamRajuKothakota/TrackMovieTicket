# Cinema — Hyderabad Movie Ticket Alert App

Minimal, personal-use, zero-cost Progressive Web App (PWA) for tracking **Now Showing** and **Upcoming (Next 10 Days)** movies in **Hyderabad, India** and getting notified immediately when tickets open for your exact preferences.

## Exact Flow
1. **Home Screen** — Two sections: **Now Showing** and **Upcoming (Next 10 Days)**.
2. **Movie Selection** — Tap any movie, then tap **Set Alert**.
3. **Alert Configuration Flow**:
   - Step 1: Language Selection
   - Step 2: Format Selection
   - Step 3: Date Selection
   - Step 4: Theatre Selection (vertical stack, theatre name on left, checkbox on right; strictly min 1, max 5)
   - Step 5: Confirm Alert (**Alert Me**)
4. **Notification Format** (separate alert per theatre when multiple theatres open):
   ```
   Movie: <movie name>
   Theatre: <theatre name>
   Date: <date>
   Status: Tickets Open
   ```

## Free Mobile Hosting (GitHub Pages + PWA)
1. Create a new GitHub repository and push this folder to `main`.
2. In GitHub: **Settings → Pages → Source → GitHub Actions**.
3. Open your GitHub Pages URL on Android/iOS and tap **Add to Home Screen** to install **Cinema** like a native app (no Play Store fee, no APK sideloading needed).

## Free Notifications (Pick One or Both)
### Option A — `ntfy.sh` (Simplest, ~1 minute)
1. Install the free **ntfy** app on your phone.
2. Subscribe to a private, hard-to-guess topic name (e.g., `cinema-hyd-9x4k2m`).
3. Add `NTFY_TOPIC` as a GitHub Repository Secret (**Settings → Secrets and variables → Actions**).
4. Also paste the same topic inside the app's **Settings** gear to test instantly.

### Option B — Telegram Bot
1. Message `@BotFather` → `/newbot` → copy the bot token.
2. Message your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` to copy your chat ID.
3. Add `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` as GitHub Secrets.

## Legal & Polite Data Sources
- **Movie Catalog**: `scripts/fetch_movies.py` uses the free, official **TMDB API** (`region=IN`) when you add `TMDB_API_KEY` as a GitHub Secret. Without a key, a sample Hyderabad catalog is shown so the app works immediately.
- **Booking Availability**: Neither BookMyShow nor District by Zomato offers an open public REST API, and both enforce bot/WAF limits. `scripts/providers.py` strictly avoids bypassing anti-bot or CAPTCHA gates and cleanly supports a custom JSON feed (`SHOWTIMES_FEED_URL` secret) or local snapshot file (`SHOWTIMES_FILE`).

### Expected `SHOWTIMES_FEED_URL` JSON Shape
```json
{
  "showtimes": [
    {
      "movieId": "golkonda-echoes-sample",
      "movieTitle": "Golkonda Echoes",
      "language": "Telugu",
      "format": "IMAX 2D",
      "date": "2026-12-26",
      "theatreId": "prasads-multiplex",
      "theatreName": "Prasads Multiplex: Hyderabad",
      "status": "open"
    }
  ]
}
```

## Optional 24/7 GitHub Sync
Open **Settings** in the app and enable **GitHub Actions Sync** with a fine-grained Personal Access Token (`contents: write` on this repo only). Clicking **Alert Me** then updates `public/data/alerts.json` directly so the scheduled GitHub Action checks every 15 minutes even when your phone is locked.

## Local Development & Tests
```bash
npm install
npm run dev          # Local dev server
npm run build        # Type-check + production bundle
python -m unittest discover -s scripts -p "test_*.py" -v
```
