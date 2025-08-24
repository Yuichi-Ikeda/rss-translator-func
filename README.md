# RSS Translator : 英語の RSS Feed を日本語に翻訳して配信

## 概要

`rss.json` で指定した英語の RSS 情報を、毎朝9時 (UTC 0:00) に自動取得し、LLM で日本語に翻訳してメール配信する Azure Functions アプリケーション

```json
[
  { "title": "OpenAI News", "url": "https://openai.com/news/rss.xml" },
  { "title": "GitHub Changelog", "url": "https://github.blog/changelog/feed/" },
  { "title": "Visual Studio Code Updates", "url": "https://code.visualstudio.com/feed.xml" }
]
```

## 主な機能

- **タイマー起動 :** 日本時間で毎朝 AM 9:00（UTC 0:00）に実行し、前日に発表された更新情報を自動取得
- **AI 翻訳 :** Azure OpenAI を利用した高品質な日本語翻訳
- **メール配信 :** Azure Communication Services を使用した HTML メール送信

## 必要な環境・サービス

- Python 3.11 以上
- VSCode - Azure Functions Core Tools
- Azure OpenAI Service
- Azure Communication Services (Email)

## セットアップ手順

### 1. リポジトリのクローン
```cmd
git clone <repository-url>
cd rss-translator-func
```

### 2. 仮想環境を作成してアクティブにします
```sh
python -m venv .venv
source .venv/bin/activate  # Windowsの場合は `.venv\Scripts\activate`
```

### 3. 必要なパッケージのインストール
```cmd
pip install -r requirements.txt
```

### 4. 環境変数の設定

`local.settings.json` ファイルを作成し、以下の設定値を記入：

```json
{
  "IsEncrypted": false,
  "Values": {
    "AzureWebJobsStorage": "",
    "FUNCTIONS_WORKER_RUNTIME": "python",
    "AZURE_OPENAI_ENDPOINT": "https://your-openai-resource.openai.azure.com/",
    "AZURE_OPENAI_API_KEY": "your-openai-api-key",
    "MODEL_DEPLOYMENT_NAME": "gpt-4.1",
    "MAIL_CONNECTION_STRING": "endpoint=https://your-acs.communication.azure.com/;accesskey=your-access-key",
    "SENDER_ADDRESS": "DoNotReply@sender.com",
    "RECIPIENT_ADDRESS": "recipient@example.com"
  }
}
```

### 5. ローカル実行
```cmd
func host start
```

## プロジェクト構成

```
function_app.py         # Azure Functions エントリポイント（タイマートリガー）
rss_reader.py           # RSS Feeds 取得処理
translate.py            # 翻訳/HTML 生成/メール送信/ファイル出力
requirements.txt        # 必要なPythonパッケージ一覧
rss.json                # 翻訳対象の英語の RSS Feeds 情報
```

`translate.py` にて `email_client` が未設定 `None` の場合は `output/` 配下に HTML ファイルを保存します（開発時の確認用）

出力例（ファイル名）
- `OpenAI News.html`
- `GitHub Changelog.html`
- `VS Code blog announcements.html`


## ログとモニタリング

- Azure Application Insights と連携
- 実行ログとエラー情報を記録

## セキュリティ

- API キーや接続文字列は環境変数で管理（Managed ID への変更を推奨）
- `local.settings.json` は Git 管理対象外

## ライセンス
This project is licensed under the MIT License, see the LICENSE file for details
