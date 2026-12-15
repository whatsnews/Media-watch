import os, json, re, time, hashlib
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse
import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
NEWS_FILE = os.path.join(ROOT, "news.json")
MAX_STORIES = 500

# Search phrases are deliberately scoped to Muddenahalli institutions and
# One World One Family Mission. Add/validate local-language spellings over time.
QUERY_GROUPS = [
    ['"Sadguru Sri Madhusudan Sai"', '"Sri Madhusudan Sai"', '"One World One Family Mission"'],
    ['"Sathya Sai Grama"', '"Muddenahalli" "Madhusudan Sai"', '"Sri Sathya Sai University for Human Excellence"'],
    ['"SSSUHE"', '"SMSIMSR"', '"SaiSure"'],
    ['"KC Valley Water Project"', '"Rural AI Skilling and Experience Centre"', '"Madiyala Narayana Bhat Centre"'],
    ['"PeopleShores" "Madhusudan Sai"', '"IIT Bombay" "SSSUHE"', '"Rotary" "Madhusudan Sai"'],
    ['"ಸದ್ಗುರು ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ"', '"ಶ್ರೀ ಮಧುಸೂದನ್ ಸಾಯಿ"', '"ಒನ್ ವರ್ಲ್ಡ್ ಒನ್ ಫ್ಯಾಮಿಲಿ ಮಿಷನ್"'],
    ['"ಸತ್ಯಸಾಯಿ ಗ್ರಾಮ"', '"ಮುದ್ದೇನಹಳ್ಳಿ" "ಮಧುಸೂದನ್ ಸಾಯಿ"', '"ಸಾಯಿಸೂರ್"'],
]

def norm_url(url):
    try:
        p = urlparse(url.strip())
        if not p.scheme or not p.netloc:
            return url.strip()
        # Remove tracking query and fragment; retain path.
        return urlunparse((p.scheme.lower(), p.netloc.lower(), p.path.rstrip('/'), '', '', ''))
    except Exception:
        return url.strip()

def category_for(text):
    t = text.lower()
    if any(x in t for x in ['health', 'hospital', 'medical', 'cancer', 'cardiac', 'transplant', 'smsimsr', 'healthcare', 'ಆರೋಗ್ಯ', 'ಆಸ್ಪತ್ರೆ']):
        return 'Health'
    if any(x in t for x in ['education', 'university', 'school', 'college', 'iit', 'student', 'ಶಿಕ್ಷಣ', 'ವಿಶ್ವವಿದ್ಯಾಲಯ']):
        return 'Education'
    if any(x in t for x in ['saisure', 'nutrition', 'nutrition', 'anganwadi', 'mother', 'child', 'ಪೌಷ್ಟಿಕ', 'ಪೋಷಣೆ']):
        return 'Nutrition'
    if any(x in t for x in ['water', 'kc valley', 'drinking water', 'ನೀರು']):
        return 'Water'
    if any(x in t for x in ['artificial intelligence', ' ai ', 'machine learning', 'skilling', 'rice', 'technology', 'ಕೃತಕ ಬುದ್ಧಿಮತ್ತೆ']):
        return 'AI / Skills'
    if any(x in t for x in ['rotary', 'partnership', 'mou', 'memorandum', 'collaboration', 'peopleshores', 'ಸಹಯೋಗ']):
        return 'Partnership'
    return 'Mission / Events'

def get_results(phrases):
    query = '(' + ' OR '.join(phrases) + ')'
    params = {
        'query': query,
        'mode': 'ArtList',
        'format': 'json',
        'maxrecords': 75,
        'sort': 'DateDesc',
        'timespan': '2d'
    }
    r = requests.get('https://api.gdeltproject.org/api/v2/doc/doc', params=params, timeout=45,
                     headers={'User-Agent':'SriSathyaSaiMediaWatch/1.0'})
    r.raise_for_status()
    payload = r.json()
    return payload.get('articles', [])

def load_existing():
    try:
        with open(NEWS_FILE, encoding='utf-8') as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def send_telegram(items):
    token = os.getenv('TELEGRAM_BOT_TOKEN', '').strip()
    chat_id = os.getenv('TELEGRAM_CHAT_ID', '').strip()
    if not token or not chat_id or not items:
        return
    for item in items[:20]:
        title = item.get('headline', 'Untitled')
        url = item.get('url', '')
        lang = item.get('language') or 'Unknown'
        category = item.get('category') or 'Other'
        text = f"📰 Sri Sathya Sai Media Watch\n{title}\nSource: {item.get('source','Unknown')}\nLanguage: {lang}\nCategory: {category}\n{url}"
        try:
            requests.post(f'https://api.telegram.org/bot{token}/sendMessage',
                          json={'chat_id': chat_id, 'text': text, 'disable_web_page_preview': True},
                          timeout=20).raise_for_status()
        except Exception as e:
            print(f"Telegram delivery failed: {e}")

def main():
    existing = load_existing()
    seen = {norm_url(x.get('url','')) for x in existing if x.get('url')}
    new_items = []
    for group in QUERY_GROUPS:
        try:
            articles = get_results(group)
        except Exception as e:
            print(f"Search group failed: {e}")
            continue
        for a in articles:
            url = a.get('url','').strip()
            title = re.sub(r'\s+', ' ', a.get('title','')).strip()
            if not url or not title:
                continue
            key = norm_url(url)
            if not key or key in seen:
                continue
            seen.add(key)
            language = a.get('language') or 'Unknown'
            source = a.get('domain') or urlparse(url).netloc
            date_seen = a.get('seendate') or ''
            haystack = f"{title} {url} {source}"
            new_items.append({
                'id': hashlib.sha256(key.encode('utf-8')).hexdigest()[:16],
                'headline': title,
                'outlet': source,
                'source': source,
                'language': language,
                'type': 'Direct',
                'category': category_for(haystack),
                'project': '',
                'published': '',
                'date_seen': date_seen,
                'summary': 'Discovery result only; open the original article to verify details. A full-text summary is not yet available.',
                'url': url,
                'added': datetime.now(timezone.utc).isoformat(),
                'saved': False,
                'review_status': 'Needs review',
                'sentiment': 'Unclassified'
            })
        time.sleep(1)
    merged = (new_items + existing)[:MAX_STORIES]
    with open(NEWS_FILE, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    send_telegram(new_items)
    print(f"New matches: {len(new_items)}; archive total: {len(merged)}")

if __name__ == '__main__':
    main()
