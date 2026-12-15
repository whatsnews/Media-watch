# Sri Sathya Sai Media Watch — next-stage starter

## What this update adds
- A GitHub Actions workflow scheduled hourly (UTC) plus a manual run button.
- A starter GDELT search collector using a scoped set of English and Kannada terms.
- URL-level deduplication and a public `news.json` archive.
- Optional Telegram alerts when repository Actions secrets are configured.
- The PWA reads `news.json` and combines it with stories entered manually on the phone.

## Important limitations
- This is an initial discovery pipeline, not comprehensive Indian-language monitoring.
- GDELT indexes public news sources; coverage and language detection vary.
- It does not comprehensively monitor social media.
- It stores discovery results, not verified article text. The summary explicitly asks the editor to open and verify the original article.
- `date_seen` is the GDELT indexing/seen time, not necessarily the publisher's exact publication time.
- Review each match before treating it as confirmed coverage. Sentiment is left unclassified.
- GitHub Actions scheduled runs can be delayed and are not guaranteed to start exactly on the hour.
- The workflow writes `news.json` to the public repository. Do not place private information or Telegram tokens in repository files.

## Upload/update instructions
Upload these items into the root of the `Media-watch` repository, preserving the `.github/workflows/` folder path:
- `index.html` (replace existing)
- `manifest.webmanifest` (replace existing)
- `news.json` (new)
- `monitor.py` (new)
- `requirements.txt` (new)
- `keywords.json` (new)
- `.github/workflows/media-watch.yml` (new, exact path)

Keep existing `sw.js`, README and icon files. The icon files are already at repository root, so the manifest now points to root-level icon files.

## Configure Telegram securely
In GitHub repository:
Settings → Secrets and variables → Actions → New repository secret
Create:
- `TELEGRAM_BOT_TOKEN` = your bot token (enter it directly in GitHub; never paste it into chat or source files)
- `TELEGRAM_CHAT_ID` = your Telegram group chat ID

The workflow works without Telegram secrets; it will just skip Telegram delivery.

## Enable workflow
Open the repository's Actions tab. If GitHub asks to enable workflows, enable them. Open “Sri Sathya Sai Media Watch” and choose “Run workflow” for a manual test. The hourly schedule is `17 * * * *` UTC (22:47 India time), subject to GitHub scheduling delays.

## PWA refresh
After committing the updated files, open the PWA URL and refresh. If an old version remains, close the installed PWA and reopen it; service-worker cache may need a short time to update.
