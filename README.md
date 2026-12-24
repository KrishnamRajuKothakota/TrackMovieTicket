# Cinema — Hyderabad Movie Ticket Alert App

Minimal, personal-use Progressive Web App (PWA) for tracking **Now Showing** and **Upcoming (Next 10 Days)** movies in **Hyderabad, India** with **BookMyShow-style per-language formats**, exact theatre selection, and instant mobile alerts when tickets open.

## Exact Flow
1. **Home Screen** — Two sections: **Now Showing** and **Upcoming (Next 10 Days)**.
2. **Movie Selection** — Tap any movie to view **Languages & Formats** (grouped by language), release date, quick **BookMyShow / District** links, and the **Set Alert** button.
3. **Alert Configuration Flow**:
   - Step 1: **Language Selection** (shows each language's real available formats)
   - Step 2: **Format Selection** (strictly filtered to the selected language — never hardcoded guesses)
   - Step 3: **Date Selection**
   - Step 4: **Theatre Selection** (vertical stack, theatre name on left, checkbox on right; strictly min 1, max 5; filtered to theatres actually screening that Language + Format when provided by live feed)
   - Step 5: **Confirm Alert** (**Alert Me**)
4. **Notification Format** (separate alert per theatre when multiple theatres open):
   ```text
   Movie: <movie name>
   Theatre: <theatre name>
   Date: <date>
   Status: Tickets Open
   ```

## Live Data Sources (GitHub Secrets)
Configure these in **GitHub Repo → Settings → Secrets and variables → Actions**:

| Secret | What it unlocks | Free tier |
|---|---|---|
| `APIFY_TOKEN` | **Best BMS-exact live experience**: real-time BookMyShow Hyderabad movies, **per-language formats**, theatres per Language + Format, dates & ticket-open detection | Free monthly credits on apify.com |
| `APIFY_ACTOR_ID` *(optional)* | Override Apify actor ID (defaults to `abot-api~bookmyshow-scraper`) | — |
| `SERPAPI_API_KEY` | Legal Google Showtimes live Hyderabad theatres & formats enrichment | Free tier (100–250 searches/mo on serpapi.com) |
| `TMDB_API_KEY` | Full India movie catalog (pages 1–5, no 14-movie cap), HD posters, and upcoming 10-day releases (supports both v3 API Key & v4 Bearer token) | Free |
| `SHOWTIMES_FEED_URL` | Your own custom compliant JSON feed for live booking checks | Free |
| `NTFY_TOPIC` | Instant mobile push alerts via the free **ntfy** app | Free |
| `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` | Optional Telegram Bot push alerts | Free |

> **Credit protection:** `monitor.yml` refreshes the movie catalog every 6 hours (or on manual run) and skips live showtime API calls completely when zero alerts are in `monitoring` state.

## Free Mobile Hosting (GitHub Pages + PWA)
1. Push to `main`.
2. In GitHub: **Settings → Pages → Source → GitHub Actions**.
3. Open your GitHub Pages URL on your phone and tap **Add to Home Screen**.

## Local Development & Tests
```bash
npm install
npm run dev
npm run build
python -m unittest discover -s scripts -p "test_*.py" -v
```
