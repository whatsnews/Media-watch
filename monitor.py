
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

# Only TWO search requests per run.
QUERY_GROUPS = [
    (
        '"Sadguru Sri Madhusudan Sai" OR '
        '"Sri Madhusudan Sai" OR '
        '"One World One Family Mission" OR '
        '"Sri Sathya Sai Grama" OR '
        '"Muddenahalli" OR '
        '"SSSUHE" OR "SMSIMSR" OR '
        '"SaiSure" OR "KC Valley Water Project" OR '
        '"Rural AI Skilling" OR '
        '"Madiyala Narayana Bhat" OR '
        '("IIT Bombay" "Sri Sathya Sai") OR '
        '("PeopleShores" "Madhusudan Sai")'
    ),
    (
        '"ಶ್ರೀ ಸತ್ಯಸಾಯಿ" OR '
        '"ಸದ್ಗುರು ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ" OR '
        '"ಮುದ್ದೇನಹಳ್ಳಿ" OR '
        '"ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್" OR '
        '"ಸತ್ಯಸಾಯಿ ಗ್ರಾಮ" OR '
        '"ಮಧುಸೂದನ್ ಸಾಯಿ"'
    )
]

MISSION_TERMS = [
    "sadguru sri madhusudan sai",
    "sri madhusudan sai",
    "one world one family mission",
    "sri sathya sai grama",
    "sathya sai grama",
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
    "ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್",
    "ಸತ್ಯಸಾಯಿ ಗ್ರಾಮ",
    "ಮಧುಸೂದನ್ ಸಾಯಿ"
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


def get_results(query, group_number):
    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 10,
        "sort": "DateDesc",
        "timespan": "7d"
    }

    try:
        print(f"Sending GDELT request for group {group_number}...")

        response = requests.get(
            "https://api.gdeltproject.org/api/v2/doc/doc",
            params=params,
            timeout=30,
            headers={
                "User-Agent": "SriSathyaSaiMediaWatch/2.1"
            }
        )

        if response.status_code == 429:
            print(
                f"GDELT rate limit on group {group_number}. "
                "Skipping this group without repeated retries."
            )
            return None

        response.raise_for_status()

        try:
            data = response.json()
        except ValueError:
            print(
                f"GDELT returned invalid JSON for group {group_number}."
            )
            return None

        if not isinstance(data, dict):
            print("Unexpected GDELT response format.")
            return None

        articles = data.get("articles", [])

        if not isinstance(articles, list):
            print("GDELT articles field is not a list.")
            return None

        print(
            f"Group {group_number}: "
            f"{len(articles)} results received."
        )

        return articles

    except requests.RequestException as e:
        print(f"Group {group_number} request failed: {e}")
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
            + item["headline"][:1200] + "\n"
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
            result = response.json()

            if result.get("ok"):
                sent += 1
            else:
                print("Telegram API did not confirm delivery.")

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
        group_number = index + 1

        print(
            f"Searching group {group_number}/"
            f"{len(QUERY_GROUPS)}"
        )

        articles = get_results(query, group_number)

        if articles is None:
            failed_groups.append(group_number)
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

        # Short pause between the two requests.
        if index < len(QUERY_GROUPS) - 1:
            time.sleep(15)

    if len(failed_groups) == len(QUERY_GROUPS):
        print("Both search groups failed.")
        print("Existing archive has been preserved.")
        raise SystemExit(1)

    merged = (new_items + existing)[:MAX_STORIES]

    try:
        with open(NEWS_FILE, "w", encoding="utf-8") as f:
            json.dump(
                merged,
                f,
                ensure_ascii=False,
                indent=2
            )
    except OSError as e:
        print(f"Archive save failed: {e}")
        raise SystemExit(1)

    print(f"New relevant matches: {len(new_items)}")
    print(f"Archive total: {len(merged)}")

    if failed_groups:
        print(
            "WARNING: Partial search. "
            f"Failed groups: {failed_groups}"
        )

    send_telegram(new_items)

    print("Media Watch completed.")


if __name__ == "__main__":
    main()
