import os, logging, json, re, html, time
import openai
import feedparser
from datetime import datetime, timezone
from typing import List, Dict, Optional
from azure.communication.email import EmailClient
from email.utils import parsedate_to_datetime
from translator import translate_to_japanese, build_japanese_html_content, send_mail

SYSTEM_PROMPT = "RSS 配信の Title と Description を日本語に翻訳して下さい。固有名詞と思われる単語は英語表記のままでお願いします。先頭のラベル Title: Description: Link: PubDate: は翻訳不要です。また Link: で示される URL情報 と PubDate: で示される公開日付の情報も原文のまま残しておいて下さい。"

def fetch_updates_since(since: datetime):
    """指定日以降の RSS 更新を取得する"""
    # Initialize OpenAI client
    openai_client = init_openai()
    # Initialize Email client
    email_client = init_email_client()
    # Load RSS feeds
    feeds = load_feeds_from_json()

    for feed_info in feeds:
        url = feed_info['url']
        feed_title = feed_info['title']
        feed = feedparser.parse(url)
        if getattr(feed, "bozo", False):
            logging.warning(f"[BOZO] {url} -> {getattr(feed, 'bozo_exception', None)}")

        # Build content
        results =build_content(feed, since)

        # Check if results is empty
        if not results:
            logging.info(f"No update found in {feed_title}.")
            continue  # Next feed

        # Translate content with provided OpenAI client
        text_reports = format_text_report(results)
        logging.info(text_reports)
        content_ja = translate_to_japanese(openai_client, SYSTEM_PROMPT, text_reports)
        logging.info(content_ja)

        # Build HTML content
        date = f"{since.year}年{since.month}月{since.day}日"
        content_ja_html = build_japanese_html_content(feed_title, content_ja, date)

        # Send email
        date = since.strftime('%Y-%m-%d')
        send_mail(email_client, feed_title, content_ja_html, date)        

def build_content(feed: feedparser.FeedParserDict, since: datetime) -> List[Dict]:
    results: List[Dict] = []
    for entry in feed.entries:
        dt = get_entry_datetime(entry)
        if dt is None:
            # 日付が取れないアイテムはスキップ（必要なら含める運用も可）
            continue
        if dt >= since:
            results.append({
                "title": entry.get("title", "(no title)"),
                "summary": get_entry_summary(entry),
                "link": get_entry_link(entry),
                "published_utc": dt.isoformat().replace("+00:00", "Z")
            })
    return results

def format_text_report(items: List[Dict]) -> str:
    """テキスト出力を手早く作るユーティリティ（メール本文などにそのまま使えます）。"""
    lines = []
    for it in items:
        lines.append(f"Title: {it['title']}")
        if it["summary"]:
            lines.append(f"Description: {it['summary']}")
        lines.append(f"Link: {it['link']}")
        lines.append(f"PubDate: {it['published_utc']}")
        lines.append("")  # blank line
    return "\n".join(lines).strip() or "(No items)"

def init_openai():
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    api_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2025-04-01-preview")
    if not (api_key and api_endpoint):
        raise ValueError("環境変数 AZURE_OPENAI_API_KEY と AZURE_OPENAI_ENDPOINT を設定してください。")
    else:
        return openai.AzureOpenAI(
            api_key=api_key,
            api_version=api_version,
            azure_endpoint=api_endpoint,
        )

def init_email_client():
    connection_string = os.getenv("MAIL_CONNECTION_STRING")
    if not (connection_string):
        raise ValueError("環境変数 MAIL_CONNECTION_STRING を設定してください。")
    else:
        return EmailClient.from_connection_string(connection_string)

def load_feeds_from_json(json_file_path: str = "rss.json") -> List[Dict]:
    """
    rss.jsonファイルからRSSフィード情報（title, url）を読み込む
    戻り値: [{"title": str, "url": str}] のリスト
    """
    # スクリプトファイルと同じディレクトリのrss.jsonを読み込む
    script_dir = os.path.dirname(os.path.abspath(__file__))
    json_path = os.path.join(script_dir, json_file_path)
    
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            feeds_data = json.load(f)
        return feeds_data
    except FileNotFoundError:
        logging.error(f"RSS設定ファイルが見つかりません: {json_path}")
        return []
    except (json.JSONDecodeError, KeyError) as e:
        logging.error(f"RSS設定ファイルの読み込みに失敗しました: {e}")
        return []

def strip_html(s: str) -> str:
    """非常に軽量なHTMLタグ除去。必要ならBeautifulSoupに差し替え可。"""
    if not s:
        return ""
    # CDATA内のHTMLもそのまま来ることがあるのでタグを落とす
    text = re.sub(r"<[^>]+>", "", s)
    return html.unescape(text).strip()

def to_utc(dt: datetime) -> datetime:
    """tz未設定ならUTCとみなしてUTC化。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def struct_time_to_utc(st: time.struct_time) -> datetime:
    """feedparserの *_parsed (struct_time) をUTC datetimeへ。"""
    # struct_timeはローカル時刻扱いになりうるため、time.mktimeでepoch→UTCへ
    # ※UTCに直すためにfromtimestamp(..., tz=UTC)を使用
    return datetime.fromtimestamp(time.mktime(st), tz=timezone.utc)

def get_entry_datetime(entry) -> Optional[datetime]:
    """エントリの日付を取得(UTC)。なければNone。"""
    # 1) *_parsed 系（推奨）
    for k in ("published_parsed", "updated_parsed", "created_parsed", "issued_parsed"):
        st = entry.get(k)
        if st:
            try:
                return struct_time_to_utc(st)
            except Exception:
                pass
    # 2) 文字列系をパース
    for k in ("published", "updated", "created", "issued", "dc:date", "date"):
        s = entry.get(k)
        if s:
            try:
                dt = parsedate_to_datetime(s)
                return to_utc(dt)
            except Exception:
                continue
    return None

def get_entry_link(entry) -> str:
    if "link" in entry and entry.link:
        return entry.link
    for l in entry.get("links", []) or []:
        if l.get("rel") in (None, "alternate") and l.get("href"):
            return l["href"]
    return ""

def get_entry_summary(entry) -> str:
    if entry.get("summary"):
        return strip_html(entry.summary)
    if entry.get("description"):
        return strip_html(entry.description)
    contents = entry.get("content")
    if contents and isinstance(contents, list) and contents[0].get("value"):
        return strip_html(contents[0]["value"])
    return ""