import os
import logging
from datetime import timezone
from email.utils import parsedate_to_datetime

def translate_to_japanese(openai_client, sysytem_prompt, user_prompt):
    try:
        response = openai_client.chat.completions.create(
            model=os.getenv("MODEL_DEPLOYMENT_NAME"),
            messages=[
                {"role": "system", "content": f"{sysytem_prompt}"},
                {"role": "user", "content": f"{user_prompt}"}
            ]
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"(翻訳エラー: {e})"

def build_japanese_html_content(title, content_ja, date):
    """content_ja から Title, Description, Link, PubDate を正確に抽出して HTML を生成する。

    - Title/Description/Link/PubDate のラベルは英語固定想定。
    - Description は複数行に渡る想定で、次のラベル行が現れるまでを Description として取り込む。
    - 複数アイテムにも対応（"Title:" が現れたら新規アイテム開始）。
    """

    # ベース HTML/CSS
    html = """<!DOCTYPE html>
    <html lang="ja">
    <head>
    <meta charset="UTF-8">
    <title>""" + title + """ - """ + date + """</title>
    <style>
        body {
        font-family: "Hiragino Kaku Gothic ProN", "Meiryo", sans-serif;
        background-color: #fafafa;
        color: #333;
        line-height: 1.6;
        padding: 0px;
        }
        .item {
        background-color: #fff;
        border: 1px solid #ddd;
        border-left: 5px solid #4a90e2;
        padding: 10px;
        margin-bottom: 10px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }
        .item h3 {
        margin-top: 0;
        color: #2c3e50;
        }
        .item p {
        margin: 10px 0 0 0;
        }
        .item a {
        color: #4a90e2;
        text-decoration: none;
        }
        .item a:hover {
        text-decoration: underline;
        }
        .pubdate {
        font-size: 0.9em;
        color: #888;
        }
    </style>
    </head>
    <body>"""

    # パース
    items = []
    current = None
    in_description = False

    def start_new_item():
        return {"title": "", "desc_lines": [], "link": "", "pubdate": ""}

    def flush_current():
        nonlocal current
        if current is not None:
            # 正規化
            desc = "\n".join(current["desc_lines"]).strip()
            items.append({
                "title": current["title"].strip(),
                "description": desc,
                "link": current["link"].strip(),
                "pubdate": current["pubdate"].strip(),
            })
        current = None

    for raw in (content_ja or "").splitlines():
        line = raw.rstrip()
        s = line.strip()
        # ラベル検出
        if s.startswith("Title:"):
            # 既存アイテムを確定
            if current is not None:
                flush_current()
            current = start_new_item()
            current["title"] = s[len("Title:"):].strip()
            in_description = False
            continue
        if s.startswith("Description:"):
            if current is None:
                current = start_new_item()
            first = s[len("Description:"):].strip()
            if first:
                current["desc_lines"].append(first)
            in_description = True
            continue
        if s.startswith("Link:"):
            if current is None:
                current = start_new_item()
            current["link"] = s[len("Link:"):].strip()
            in_description = False
            continue
        if s.startswith("PubDate:"):
            if current is None:
                current = start_new_item()
            current["pubdate"] = s[len("PubDate:"):].strip()
            in_description = False
            continue

        # ラベルでない行
        if current is not None and in_description:
            current["desc_lines"].append(line)
        else:
            # 説明以外の自由テキストは無視（要件外）
            pass

    # 最終アイテムを確定
    if current is not None:
        flush_current()

    # HTML 出力
    html += f"<h2>{title} - {date}</h2>"
    for it in items:
        html += "<div class='item'>"
        if it.get("title"):
            html += f"<h3>{it['title']}</h3>"
        if it.get("description"):
            # 改行を保持
            desc_html = it["description"].replace("\n", "<br>")
            html += f"<p>{desc_html}</p>"
        if it.get("link"):
            html += f"<p><a href='{it['link']}' target='_blank'>記事を読む</a></p>"
        if it.get("pubdate"):
            html += f"<p class='pubdate'>公開日: {format_japanese_date(it['pubdate'])}</p>"
        html += "</div>"

    html += "</body></html>"
    return html

def format_japanese_date(pub_date_str):
    """英語/RFC2822 pubDate を日本語表記 (UTC) に変換"""
    try:
        dt = parsedate_to_datetime(pub_date_str)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        else:
            dt = dt.replace(tzinfo=timezone.utc)
        return f"{dt.year}年{dt.month}月{dt.day}日 {dt.hour:02d}:{dt.minute:02d} UTC"
    except Exception:
        return pub_date_str

def send_mail(email_client, subject, html, date):
    """メールを送信する"""
    try:
        if not email_client:
            write_html_file(f"{subject}.html", html)
        else:
            sender_address = os.getenv("SENDER_ADDRESS")
            recipient_address = os.getenv("RECIPIENT_ADDRESS")
            message = {
                "senderAddress": sender_address,
                "recipients": {
                    "to": [{"address": recipient_address}]
                },
                "content": {
                    "subject": f"{subject} <{date}>",
                    "html": html
                },
                
            }
            poller = email_client.begin_send(message)
            result = poller.result()
            logging.info(f"Email result : {result}")
    except Exception as ex:
        logging.error(ex)

def write_html_file(file_name, content_ja_html):
    """HTMLファイルに書き込む"""
    os.makedirs("output", exist_ok=True)
    file_path = os.path.join("output", file_name)
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content_ja_html)