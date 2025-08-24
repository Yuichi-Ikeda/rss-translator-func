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
        margin: 10px 0, 0, 0;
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
    html += f"<h2>{title} - {date}</h2>"
    for block in content_ja.strip().split("\n\n"):
        html += "<div class='item'>"
        for line in block.split("\n"):
            if line.startswith("Title:"):
                html += f"<h3>{line[6:].strip()}</h3>"
            elif line.startswith("Description:"):
                html += f"<p>{line[12:].strip()}</p>"
            elif line.startswith("Link:"):
                html += f"<p><a href='{line[5:].strip()}' target='_blank'>記事を読む</a></p>"
            elif line.startswith("PubDate:"):
                html += f"<p class='pubdate'>公開日: {format_japanese_date(line[8:].strip())}</p>"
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