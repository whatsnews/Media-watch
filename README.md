# Sri Sathya Sai Media Watch — PWA starter

This is a mobile-first Progressive Web App prototype for tracking media clippings related to Muddenahalli-based institutions and One World One Family Mission.

## What works now
- Mobile-friendly dashboard
- Manual story entry
- Search and filter by language and coverage type
- Save/bookmark stories
- CSV export and JSON backup/restore
- Offline app shell after first successful load
- Add to Android Home Screen when served from a secure HTTPS origin

## Important limitations
This is **not yet a live media-monitoring service**. It does not crawl news websites, run hourly jobs, sync data across devices, or send Telegram alerts. Entries are stored in the browser's local storage on the device and can be lost if browser data is cleared. Export regular JSON backups.

## Install on Android
A PWA must be served from HTTPS (or localhost for development). After publishing these static files to an HTTPS website:
1. Open the website in Chrome on Android.
2. Open Chrome menu (⋮).
3. Choose **Install app** or **Add to Home screen**.
4. Confirm. The icon will appear on the Home Screen.

## Local testing on a computer
Run a local development server from this folder, for example:
`python -m http.server 8000`
Then open `http://localhost:8000`. This localhost setup is for testing on that computer; it does not by itself make the app installable on a phone over your Wi-Fi.

## Next engineering stage
Connect a secure backend for hourly source discovery, canonical URL and near-duplicate detection, translation/metadata extraction, review workflow, Telegram alerts, and cross-device archive sync. Keep bot credentials on the backend; never place Telegram bot tokens in the PWA frontend.
