# Cinema — Hyderabad Movie Ticket Alert App

Minimal, personal-use, **100% free (zero credit card, zero billing risk)** Progressive Web App (PWA) for tracking **Now Showing** and **Upcoming (Next 10 Days)** movies in **Hyderabad, India** with **real-time per-language formats**, live Hyderabad theatres, and instant mobile alerts when tickets open.

## Live Data Source — District by Zomato (\$0 Forever)
- `scripts/district_scraper.py` fetches real-time Hyderabad data directly from **District by Zomato** (whose `robots.txt` explicitly sets `Allow: /` for `User-Agent: *`), with an honest `User-Agent` and polite 2-second delay between requests:
  - **Now Showing**: All currently running movies in Hyderabad with real HD posters, censor ratings, duration, and **exact per-language formats** (`formatsByLanguage` from `movie_variants`).
  - **Upcoming (Next 10 Days)**: Real upcoming releases within the next 10 days (`IST`).
  - **Live Showtime Alerts**: Checks exact open sessions, dates, and Hyderabad theatres only for movies with active `monitoring` alerts.
- **Zero API keys required** for movie catalog, formats, theatres, or showtimes!
- **Why not direct BookMyShow scraping?** BookMyShow's edge firewall returns `HTTP 403 Forbidden` to standard automated HTTP requests even on its public sitemaps (`robots.txt` is readable, pages are blocked). This project never bypasses WAF/anti-bot gates or CAPTCHAs.

## Exact UX Flow
1. **Home Screen** — **Now Showing** and **Upcoming (Next 10 Days)**.
2. **Movie Selection** — Shows **Languages & Formats** grouped by language, release date, direct **District / BookMyShow** links, and the **Set Alert** button.
3. **Alert Configuration Flow**:
   - Step 1: **Language Selection** (shows available formats for each language)
   - Step 2: **Format Selection** (strictly filtered to the selected language)
   - Step 3: **Date Selection** (uses real `showDates` when open)
   - Step 4: **Theatre Selection** (vertical stack, name on left, checkbox on right; min 1, max 5 strictly enforced; filtered to real cinemas screening that Language + Format when available)
   - Step 5: **Confirm Alert** (**Alert Me**)
4. **Notification Format** (separate alert per theatre when multiple theatres open):
   ```text
   Movie: <movie name>
   Theatre: <theatre name>
   Date: <date>
   Status: Tickets Open
   ```

## Optional Free Secrets (GitHub Repo → Settings → Secrets and variables → Actions)
- `NTFY_TOPIC`: Instant free mobile push alerts via the **ntfy** app (simplest!)
- `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`: Optional free Telegram Bot push alerts
- *(Optional fallback only)* `TMDB_API_KEY`, `SHOWTIMES_FEED_URL`

## Free Mobile Hosting (GitHub Pages + PWA)
1. Push to `main`.
2. In GitHub: **Settings → Pages → Source → GitHub Actions**.
3. Open your GitHub Pages URL on your phone and tap **Add to Home Screen**.

## Local Development & Tests
```bash
npm install
npm run dev
npm run build
python scripts/fetch_movies.py
python -m unittest discover -s scripts -p "test_*.py" -v
```
