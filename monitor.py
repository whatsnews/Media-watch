
import os
import json
import re
import time
import hashlib
import requests

from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

ROOT = os.path.dirname(os.path.abspath(__file__))
NEWS_FILE = os.path.join(ROOT, "news.json")
MAX_STORIES = 500

QUERY_GROUPS = [
    '"Sadguru Sri Madhusudan Sai" OR "Sri Madhusudan Sai" OR "One World One Family Mission"',
    '"Sri Sathya Sai Grama" OR "Muddenahalli" "Sri Sathya Sai"',
    '"SSSUHE" OR "Sri Sathya Sai University for Human Excellence" OR "SMSIMSR" OR "Sri Madhusudan Sai Institute of Medical Sciences"',
    '"SaiSure" OR "KC Valley Water Project" OR "Rural AI Skilling and Experience Centre" OR "Madiyala Narayana Bhat Centre"',
    '"ಶ್ರೀ ಸತ್ಯಸಾಯಿ" OR "ಸದ್ಗುರು ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ" OR "ಮುದ್ದೇನಹಳ್ಳಿ" OR "ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್"',
    '"IIT Bombay" "Sri Sathya Sai" OR "PeopleShores" "Madhusudan Sai"'
]

MISSION_TERMS = [
    "sadguru sri madhusudan sai",
    "sri madhusudan sai",
    "one world one family mission",
    "sri sathya sai grama",
    "muddenahalli",
    "sri sathya sai university for human excellence",
    "sssuhe",
    "smsimsr",
    "sri madhusudan sai institute",
    "saisure",
    "kc valley water project",
    "rural ai skilling",
    "madiyala narayana bhat",
    "ಶ್ರೀ ಸತ್ಯಸಾಯಿ",
    "ಸದ್ಗುರು ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ",
    "ಮುದ್ದೇನಹಳ್ಳಿ",
    "ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್"
]

PARTNER_TERMS = [
    "iit bombay",
    "peopleshores",
    "rotary"
]


def norm_url(url):
    try:
        p = urlparse(url.strip())

        if p.scheme not in ("http", "https") or not p.netloc:
            return ""

        return urlunparse((
            p.scheme.lower(),
            p.netloc.lower(),
            p.path.rstrip("/"),
            "",
            "",
            ""
        ))

    except Exception:
        return ""


def is_relevant(title):
    t = title.casefold()

    if any(term in t for term in MISSION_TERMS):
        return True

    has_partner = any(term in t for term in PARTNER_TERMS)

    has_mission = any(term in t for term in [
        "sathya sai",
        "madhusudan sai",
        "sssuhe",
        "smsimsr",
        "muddenahalli"
    ])

    return has_partner and has_mission


def category_for(text):
    t = text.casefold()

    if any(x in t for x in [
        "health", "hospital", "medical",
        "cancer", "cardiac", "transplant"
    ]):
        return "Health"

    if any(x in t for x in [
        "education", "university",
        "school", "college", "student"
    ]):
        return "Education"

    if any(x in t for x in [
        "saisure", "nutrition", "mother",
        "child", "anganwadi"
    ]):
        return "Nutrition"

    if any(x in t for x in [
        "water", "kc valley", "drinking water"
    ]):
        return "Water"

    if any(x in t for x in [
        "artificial intelligence", "machine learning",
        "skilling", "rice", "technology"
    ]):
        return "AI / Skills"

    if any(x in t for x in [
        "rotary", "partnership", "mou",
        "memorandum", "peopleshores", "iit bombay"
    ]):
        return "Partnership"

    return "Mission / Events"


def load_existing():
    try:
        with open(NEWS_FILE, encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]

        return []

    except (FileNotFoundError, json.JSONDecodeError):
        return []


def get_results(query):
    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 25,
        "sort": "DateDesc",
        "timespan": "7d"
    }

    for attempt in range(5):
        try:
            response = requests.get(
                "https://api.gdeltproject.org/api/v2/doc/doc",
                params=params,
                timeout=45,
                headers={
                    "User-Agent": "SriSathyaSaiMediaWatch/2.0"
                }
            )

            if response.status_code == 429:
                wait = min(20 * (attempt + 1), 90)
                print(f"GDELT rate limit. Waiting {wait} seconds.")
                time.sleep(wait)
                continue

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                print("Unexpected GDELT response format.")
                return None

            articles = data.get("articles", [])

            if not isinstance(articles, list):
                print("GDELT articles field is not a list.")
                return None

            return articles

        except (requests.RequestException, ValueError) as e:
            print(f"Search attempt {attempt + 1} failed: {e}")

            if attempt < 4:
                wait = 15 * (attempt + 1)
                time.sleep(wait)

    print("ERROR: Search group could not be completed.")
    return None


def send_telegram(items):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if not token or not chat_id:
        print("Telegram credentials are not configured.")
        return

    if not items:
        print("No new stories to send.")
        return

    sent = 0

    for item in items[:20]:
        message = (
            "Sri Sathya Sai Media Watch\n\n"
            + item["headline"][:1500] + "\n"
            + "Source: " + item["source"] + "\n"
            + "Language: " + item["language"] + "\n"
            + item["url"]
        )

        try:
            response = requests.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": message,
                    "disable_web_page_preview": True
                },
                timeout=20
            )

            response.raise_for_status()
            sent += 1

        except Exception as e:
            print(f"Telegram delivery failed: {e}")

    print(f"Telegram messages sent: {sent}")


def main():
    print("Starting Sri Sathya Sai Media Watch...")

    existing = load_existing()

    seen = {
        norm_url(x.get("url", ""))
        for x in existing
        if x.get("url")
    }

    new_items = []
    failed_groups = []

    for index, query in enumerate(QUERY_GROUPS):

        print(
            f"Searching group {index + 1}/"
            f"{len(QUERY_GROUPS)}"
        )

        articles = get_results(query)

        # None means the search failed.
        # An empty list means the search succeeded but found nothing.
        if articles is None:
            print(f"FAILED SEARCH GROUP: {index + 1}")
            failed_groups.append(index + 1)
            continue

        for article in articles:

            if not isinstance(article, dict):
                continue

            url = norm_url(article.get("url", ""))
            title = re.sub(
                r"\s+",
                " ",
                article.get("title", "")
            ).strip()

            if not url or not title or url in seen:
                continue

            if not is_relevant(title):
                print(f"Rejected unrelated result: {title}")
                continue

            seen.add(url)

            source = (
                article.get("domain", "")
                or urlparse(url).netloc
            )

            language = article.get("language", "Unknown")
            date_seen = article.get("seendate", "")

            new_items.append({
                "id": hashlib.sha256(
                    url.encode()
                ).hexdigest()[:16],

                "headline": title,
                "outlet": source,
                "source": source,
                "language": language,
                "type": "Direct",
                "category": category_for(title),
                "project": "",
                "published": "",
                "date_seen": date_seen,
                "summary": (
                    "Discovery result only. "
                    "Verify the original article."
                ),
                "url": url,
                "added": datetime.now(
                    timezone.utc
                ).isoformat(),
                "saved": False,
                "review_status": "Needs review",
                "sentiment": "Unclassified"
            })

        # Pause between query groups to reduce rate limiting.
        if index < len(QUERY_GROUPS) - 1:
            time.sleep(20)

    # If every search failed, preserve the old archive.
    if len(failed_groups) == len(QUERY_GROUPS):
        print("All search groups failed. Archive not changed.")
        raise SystemExit(1)

    merged = (new_items + existing)[:MAX_STORIES]

    # Save archive before sending Telegram alerts.
    with open(NEWS_FILE, "w", encoding="utf-8") as f:
        json.dump(
            merged,
            f,
            ensure_ascii=False,
            indent=2
        )

    print(f"New relevant matches: {len(new_items)}")
    print(f"Archive total: {len(merged)}")

    if failed_groups:
        print(
            "WARNING: Incomplete search. "
            f"Failed groups: {failed_groups}"
        )

    send_telegram(new_items)

    print("Media Watch completed.")


if __name__ == "__main__":
    main()
