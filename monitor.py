
import os
import json
import re
import time
import html
import hashlib
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import (
    urlparse, urlunparse, urlencode, parse_qsl
)

ROOT = os.path.dirname(os.path.abspath(__file__))
NEWS_FILE = os.path.join(ROOT, "news.json")

MAX_STORIES = 500
DAYS_TO_MONITOR = 7
MAX_TELEGRAM_MESSAGES = 20

HEADERS = {
    "User-Agent": "Mozilla/5.0 SriSathyaSaiMediaWatch/4.0"
}

QUERY_GROUPS = [
    {
        "query": (
            '"Sadguru Sri Madhusudan Sai" OR '
            '"Sri Madhusudan Sai" OR '
            '"One World One Family Mission" OR '
            '"Sri Sathya Sai Grama" OR '
            '"Muddenahalli" OR '
            '"Sri Sathya Sai University for Human Excellence" OR '
            'SSSUHE OR SMSIMSR OR '
            'SaiSure OR "KC Valley Water Project" OR '
            '"Rural AI Skilling" OR '
            '"Madiyala Narayana Bhat" OR '
            '("IIT Bombay" "Sri Sathya Sai") OR '
            '("PeopleShores" "Madhusudan Sai")'
        ),
        "language": "English",
        "hl": "en-IN",
        "ceid": "IN:en"
    },
    {
        "query": (
            '"ಶ್ರೀ ಸತ್ಯಸಾಯಿ" OR '
            '"ಸದ್ಗುರು ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ" OR '
            '"ಮುದ್ದೇನಹಳ್ಳಿ" OR '
            '"ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್" OR '
            '"ಸತ್ಯಸಾಯಿ ಗ್ರಾಮ" OR '
            '"ಮಧುಸೂದನ್ ಸಾಯಿ" OR '
            '"ಸಾಯಿ ಸುರೇ" OR '
            '"ಶ್ರೀ ಸತ್ಯಸಾಯಿ ವಿಶ್ವವಿದ್ಯಾಲಯ"'
        ),
        "language": "Kannada",
        "hl": "kn",
        "ceid": "IN:kn"
    }
]

MISSION_TERMS = [
    "sadguru sri madhusudan sai",
    "sri madhusudan sai",
    "madhusudan sai",
    "one world one family mission",
    "one world one family",
    "sri sathya sai grama",
    "sri sathya sai",
    "sathya sai grama",
    "muddenahalli",
    "sri sathya sai university for human excellence",
    "university for human excellence",
    "sssuhe",
    "smsimsr",
    "sri madhusudan sai institute",
    "saisure",
    "sai sure",
    "kc valley water project",
    "kc valley",
    "rural ai skilling",
    "madiyala narayana bhat",
    "madiyala narayana bhatt",
    "madiyala narayana bhat centre",
    "ಶ್ರೀ ಸತ್ಯಸಾಯಿ",
    "ಸದ್ಗುರು ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ",
    "ಮುದ್ದೇನಹಳ್ಳಿ",
    "ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್",
    "ಸತ್ಯಸಾಯಿ ಗ್ರಾಮ",
    "ಮಧುಸೂದನ್ ಸಾಯಿ",
    "ಸಾಯಿ ಸುರೇ",
    "ಶ್ರೀ ಸತ್ಯಸಾಯಿ ವಿಶ್ವವಿದ್ಯಾಲಯ"
]

PARTNER_TERMS = [
    "iit bombay",
    "peopleshores",
    "rotary"
]

TRACKED_CONTEXT_TERMS = [
    "sathya sai",
    "madhusudan sai",
    "sssuhe",
    "smsimsr",
    "muddenahalli",
    "one world one family",
    "sri sathya sai grama"
]

TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
    "oc"
}


def clean_text(value):
    if not value:
        return ""

    value = html.unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def norm_url(url):
    try:
        p = urlparse(url.strip())

        if p.scheme not in ("http", "https") or not p.netloc:
            return ""

        query_items = [
            (key, value)
            for key, value in parse_qsl(
                p.query,
                keep_blank_values=True
            )
            if key.lower() not in TRACKING_PARAMS
        ]

        clean_query = urlencode(query_items)

        return urlunparse((
            p.scheme.lower(),
            p.netloc.lower(),
            p.path.rstrip("/"),
            "",
            clean_query,
            ""
        ))

    except Exception:
        return ""


def resolve_article_url(url):
    if not url:
        return ""

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=15,
            allow_redirects=True
        )

        final_url = response.url

        if final_url and "news.google.com" not in final_url:
            return final_url

    except requests.RequestException:
        pass

    return url


def parse_published_date(value):
    if not value:
        return None

    try:
        parsed = parsedate_to_datetime(value)

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        return parsed.astimezone(timezone.utc)

    except Exception:
        return None


def is_recent(published):
    published_dt = parse_published_date(published)

    if published_dt is None:
        return False

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=DAYS_TO_MONITOR)

    if published_dt < cutoff:
        return False

    if published_dt > now + timedelta(hours=24):
        return False

    return True



def is_relevant(title, description=""):
    text = clean_text(f"{title} {description}").casefold()

    if any(term.casefold() in text for term in MISSION_TERMS):
        return True

    has_partner = any(
        term.casefold() in text for term in PARTNER_TERMS
    )

    has_context = any(
        term.casefold() in text for term in TRACKED_CONTEXT_TERMS
    )

    return has_partner and has_context


    return has_partner and has_context


def category_for(text):
    t = clean_text(text).casefold()

    if any(x in t for x in [
        "health", "hospital", "medical",
        "cancer", "cardiac", "transplant",
        "surgery", "doctor", "patient",
        "ಆಸ್ಪತ್ರೆ", "ಆರೋಗ್ಯ", "ವೈದ್ಯಕೀಯ"
    ]):
        return "Health"

    if any(x in t for x in [
        "education", "university", "school",
        "college", "student", "academic",
        "ಶಿಕ್ಷಣ", "ವಿಶ್ವವಿದ್ಯಾಲಯ", "ವಿದ್ಯಾರ್ಥಿ"
    ]):
        return "Education"

    if any(x in t for x in [
        "saisure", "sai sure", "nutrition",
        "mother", "child", "anganwadi",
        "ಪೋಷಣೆ", "ಮಕ್ಕಳು", "ತಾಯಿ"
    ]):
        return "Nutrition"

    if any(x in t for x in [
        "water", "kc valley", "drinking water",
        "ನೀರು", "ಕುಡಿಯುವ ನೀರು"
    ]):
        return "Water"

    if any(x in t for x in [
        "artificial intelligence", "machine learning",
        "skilling", "rice", "technology",
        "ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ", "ತಂತ್ರಜ್ಞಾನ"
    ]):
        return "AI / Skills"

    if any(x in t for x in [
        "rotary", "partnership", "mou",
        "memorandum", "peopleshores", "iit bombay",
        "ಒಪ್ಪಂದ", "ಸಹಯೋಗ"
    ]):
        return "Partnership"

    return "Mission / Events"


def project_for(text):
    t = clean_text(text).casefold()

    projects = [
        (
            "SMSIMSR",
            ["smsimsr", "sri madhusudan sai institute"]
        ),
        (
            "SSSUHE",
            [
                "sssuhe",
                "university for human excellence"
            ]
        ),
        (
            "SaiSure",
            ["saisure", "sai sure"]
        ),
        (
            "KC Valley Water Project",
            ["kc valley"]
        ),
        (
            "Rural AI Skilling",
            ["rural ai", "artificial intelligence",
             "machine learning", "ai centre", "ai center"]
        ),
        (
            "Madiyala Narayana Bhat Centre",
            ["madiyala narayana bhat"]
        ),
        (
            "PeopleShores",
            ["peopleshores"]
        ),
        (
            "One World One Family Mission",
            ["one world one family"]
        ),
        (
            "Sathya Sai Grama",
            ["sathya sai grama", "muddenahalli"]
        )
    ]

    for project, terms in projects:
        if any(term in t for term in terms):
            return project

    return "General Mission"


def load_existing():
    try:
        with open(NEWS_FILE, encoding="utf-8") as f:
            data = json.load(f)

        if isinstance(data, list):
            return [
                item for item in data
                if isinstance(item, dict)
            ]

        return []

    except (FileNotFoundError, json.JSONDecodeError):
        return []


def get_results(group, group_number):
    params = {
        "q": group["query"] + " when:7d",
        "hl": group["hl"],
        "gl": "IN",
        "ceid": group["ceid"]
    }

    url = (
        "https://news.google.com/rss/search?"
        + urlencode(params)
    )

    for attempt in range(3):
        try:
            print(
                f"Searching group {group_number}, "
                f"attempt {attempt + 1}/3..."
            )

            response = requests.get(
                url,
                headers=HEADERS,
                timeout=30
            )

            if response.status_code == 429:
                wait_time = 30 * (attempt + 1)
                print(
                    f"Rate limited. Waiting {wait_time} seconds."
                )

                if attempt < 2:
                    time.sleep(wait_time)
                    continue

                return None

            response.raise_for_status()

            root = ET.fromstring(response.content)
            channel = root.find("channel")

            if channel is None:
                print("Invalid RSS response.")
                return None

            articles = []

            for item in channel.findall("item"):
                title = clean_text(
                    item.findtext("title", "")
                )

                link = item.findtext("link", "").strip()
                pubdate = item.findtext("pubDate", "").strip()

                description = clean_text(
                    item.findtext("description", "")
                )

                source_node = item.find("source")

                source = (
                    clean_text(source_node.text)
                    if source_node is not None and source_node.text
                    else ""
                )

                if title and link:
                    articles.append({
                        "title": title,
                        "url": link,
                        "published": pubdate,
                        "source": source,
                        "description": description,
                        "language": group["language"]
                    })

            print(
                f"Group {group_number}: "
                f"{len(articles)} RSS results received."
            )

            return articles

        except (requests.RequestException, ET.ParseError) as e:
            print(f"Search failed: {e}")

            if attempt < 2:
                time.sleep(30 * (attempt + 1))

    return None


def send_telegram(items):
    token = os.getenv(
        "TELEGRAM_BOT_TOKEN", ""
    ).strip()

    chat_id = os.getenv(
        "TELEGRAM_CHAT_ID", ""
    ).strip()

    if not token or not chat_id:
        print("Telegram credentials are not configured.")
        return

    if not items:
        print("No new stories. No Telegram alert sent.")
        return

    sent = 0

    for item in items[:MAX_TELEGRAM_MESSAGES]:
        pub_date = item.get("published", "")
        parsed_date = parse_published_date(pub_date)

        if parsed_date:
            date_text = parsed_date.strftime("%d-%m-%Y")
        else:
            date_text = "Date unavailable"

        message = (
            "SRI SATHYA SAI MEDIA WATCH\n\n"
            + item.get("headline", "No headline")[:1000]
            + "\n\n"
            + "Source: " + item.get("source", "Not available")
            + "\n"
            + "Language: " + item.get("language", "Not available")
            + "\n"
            + "Date: " + date_text
            + "\n"
            + "Category: " + item.get("category", "Unclassified")
            + "\n"
            + "Project: " + item.get("project", "General Mission")
            + "\n\n"
            + "Link: " + item.get("url", "")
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
                print("Telegram API error:", result)

        except Exception as e:
            print(f"Telegram delivery failed: {e}")

        time.sleep(1)

    print(f"Telegram messages sent: {sent}")


def main():
    print("Starting Sri Sathya Sai Media Watch...")
    print("Monitoring window: last 7 days")

    existing = load_existing()

    seen = set()

    for item in existing:
        old_url = norm_url(item.get("url", ""))

        if old_url:
            seen.add(old_url)

    new_items = []
    failed_groups = []

    for index, group in enumerate(QUERY_GROUPS):
        group_number = index + 1

        articles = get_results(group, group_number)

        if articles is None:
            failed_groups.append(group_number)
            continue

        for article in articles:
            title = clean_text(article.get("title", ""))
            description = article.get("description", "").strip()
            published = article.get("published", "")
            raw_url = article.get("url", "")

            if not title or not raw_url:
                continue

            if not is_recent(published):
                print(
                    "Skipped old or undated story:",
                    title[:100]
                )
                continue

                            if not is_relevant(title, description):
                print(
                    "Skipped unrelated story:",
                    title[:100]
                )
                continue

            resolved_url = resolve_article_url(raw_url)
            url = norm_url(resolved_url)

            if not url or url in seen:
                continue

            seen.add(url)

            source = article.get("source", "").strip()

            if not source:
                source = urlparse(url).netloc

            summary = article.get("description", "").strip()

            if not summary:
                summary = (
                    "RSS summary not available. "
                    "Please verify the original article."
                )

            story_text = title + " " + summary

            new_items.append({
                "id": hashlib.sha256(
                    url.encode("utf-8")
                ).hexdigest()[:16],

                "headline": title,
                "outlet": source,
                "source": source,
                "language": article.get("language", "Unknown"),
                "type": "News RSS",
                "category": category_for(story_text),
                "project": project_for(story_text),
                "published": published,

                "date_seen": datetime.now(
                    timezone.utc
                ).isoformat(),

                "summary": summary[:1500],
                "url": url,

                "added": datetime.now(
                    timezone.utc
                ).isoformat(),

                "saved": False,
                "review_status": "Needs review",
                "sentiment": "Unclassified"
            })

        if index < len(QUERY_GROUPS) - 1:
            time.sleep(5)

    if len(failed_groups) == len(QUERY_GROUPS):
        print("All search groups failed.")
        print("Existing archive has been preserved.")
        raise SystemExit(1)

    merged = (new_items + existing)[:MAX_STORIES]

    try:
        temp_file = NEWS_FILE + ".tmp"

        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(
                merged,
                f,
                ensure_ascii=False,
                indent=2
            )

        os.replace(temp_file, NEWS_FILE)

    except OSError as e:
        print(f"Archive save failed: {e}")
        raise SystemExit(1)

    print("--------------------------------")
    print(f"New relevant stories: {len(new_items)}")
    print(f"Archive total: {len(merged)}")

    if failed_groups:
        print(f"WARNING: Failed groups: {failed_groups}")

    send_telegram(new_items)

    print("Media Watch completed successfully.")


if __name__ == "__main__":
    main()
