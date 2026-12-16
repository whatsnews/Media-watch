
import os
import json
import re
import time
import hashlib
import requests
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse, urlunparse, urlencode

ROOT = os.path.dirname(os.path.abspath(__file__))
NEWS_FILE = os.path.join(ROOT, "news.json")
MAX_STORIES = 500

HEADERS = {
    "User-Agent": "Mozilla/5.0 SriSathyaSaiMediaWatch/3.0"
}

QUERY_GROUPS = [
    {
        "query": (
            '"Sadguru Sri Madhusudan Sai" OR '
            '"Sri Madhusudan Sai" OR '
            '"One World One Family Mission" OR '
            '"Sri Sathya Sai Grama" OR '
            '"Muddenahalli" OR SSSUHE OR SMSIMSR OR '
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
            '"ಮಧುಸೂದನ್ ಸಾಯಿ"'
        ),
        "language": "Kannada",
        "hl": "kn",
        "ceid": "IN:kn"
    }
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
            p.query,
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

def resolve_article_url(url):
    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=15,
            allow_redirects=True
        )
        final_url = response.url

        if "news.google.com" not in final_url:
            return final_url

    except requests.RequestException:
        pass

    return url
def get_results(group, group_number):
    params = {
        "q": group["query"] + " when:7d",
        "hl": group["hl"],
        "gl": "IN",
        "ceid": group["ceid"]
    }

    url = "https://news.google.com/rss/search?" + urlencode(params)

    for attempt in range(3):
        try:
            print(
                f"Searching Google News group {group_number}, "
                f"attempt {attempt + 1}/3..."
            )

            response = requests.get(
                url,
                headers=HEADERS,
                timeout=30
            )

            if response.status_code == 429:
                wait_time = 30 * (attempt + 1)
                print(f"Rate limit. Waiting {wait_time} seconds.")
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
                title = item.findtext("title", "").strip()
                link = item.findtext("link", "").strip()
                link = resolve_article_url(link) if link else ""
                pubdate = item.findtext("pubDate", "").strip()

                source_node = item.find("source")
                source = (
                    source_node.text.strip()
                    if source_node is not None and source_node.text
                    else ""
                )

                if title and link:
                    articles.append({
                        "title": title,
                        "url": link,
                        "published": pubdate,
                        "source": source,
                        "language": group["language"]
                    })

            print(
                f"Group {group_number}: "
                f"{len(articles)} articles received."
            )
            return articles

        except (requests.RequestException, ET.ParseError) as e:
            print(f"Search failed: {e}")
            if attempt < 2:
                time.sleep(30 * (attempt + 1))

    return None




def send_telegram(items):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()

    if not token or not chat_id:
        print("Telegram credentials are not configured.")
        return

    if not items:
                message = (
                    "Sri Sathya Sai Media Watch\n\n"
                    "Telegram connection test successful.\n"
                    "Media monitoring is active.\n"
                    "No new stories found in this run."
                )
                items_to_send = [None]
    else:
        items_to_send = items[:20]

    sent = 0

    for item in items_to_send:
        if item is None:
            message = (
                "Sri Sathya Sai Media Watch\n\n"
                "Telegram connection test successful.\n"
                "Media monitoring is active.\n"
                "No new stories found in this run."
            )
            
        else:
            pub_date = item.get("published", "")
            try:
                parsed_date = parsedate_to_datetime(pub_date)
                date_text = parsed_date.strftime("%d-%m-%Y")
            except Exception:
                date_text = pub_date or "Date unavailable"

            message = (
                "Sri Sathya Sai Media Watch\n\n"
                + item["headline"][:1200] + "\n"
                + "Source: " + item["source"] + "\n"
                + "Language: " + item["language"] + "\n"
                + "Date: " + date_text + "\n"
                + "Link: " + item["url"]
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
            result = response.json()
            print("Telegram API response:", result)

            if result.get("ok"):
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

    for index, group in enumerate(QUERY_GROUPS):
        group_number = index + 1

        articles = get_results(group, group_number)

        if articles is None:
            failed_groups.append(group_number)
            continue

        for article in articles:
            title = re.sub(
                r"\s+", " ", article["title"]
            ).strip()

            url = norm_url(article["url"])

            if not title or not url or url in seen:
                continue

            if not is_relevant(title):
                continue

            seen.add(url)

            published = article.get("published", "")

            new_items.append({
                "id": hashlib.sha256(
                    url.encode()
                ).hexdigest()[:16],
                "headline": title,
                "outlet": article.get("source", ""),
                "source": article.get("source", ""),
                "language": article["language"],
                "type": "News RSS",
                "category": category_for(title),
                "project": "",
                "published": published,
                "date_seen": datetime.now(
                    timezone.utc
                ).isoformat(),
                "summary": (
                    "Google News RSS discovery. "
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

        if index < len(QUERY_GROUPS) - 1:
            time.sleep(5)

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
        print(f"WARNING: Failed groups: {failed_groups}")

    send_telegram(new_items)

    print("Media Watch completed successfully.")


if __name__ == "__main__":
    main()
