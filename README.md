# PictureView — ローカルWeb画像ビューアーアプリ（MVP）

MacBook Air などをローカルサーバーとして稼働させ、同一ネットワーク内のスマートフォン・タブレット・PC のブラウザから画像を快適に閲覧・管理できる、DBレス構成の Web アプリケーションです。

---

## 主な機能

* **DBレス設計 + 自動同期 (`meta.json`)**
  * `works/` 配下の各サブディレクトリを 1 作品として自動認識します。
  * `meta.json` がない場合はファイル名の**自然順ソート**（例: `2.jpg` → `10.jpg`）で自動生成します。
  * フォルダへ画像を直接追加・削除した場合も、既存順を維持しつつ自動同期します。
* **モバイルファースト・ダークテーマ UI（共通ハンバーガーメニュー）**
  * **作品一覧画面:** 先頭画像サムネイル・タイトル・総ページ数を表示。
  * **縦スクロールビューアー画面:** Webtoon / 縦読み形式。`loading="lazy"` + `IntersectionObserver` による遅延読み込み、現在ページ表示（例: `3 / 24`）、タップによる全画面（イマーシブ）切替に対応。
  * **画像編集画面:** スマホでも操作しやすい **↑↓ボタン** および **ドラッグ＆ドロップ** での並び替え、複数画像の追加アップロード、`meta.json` への保存に対応。
* **ローカル専用セキュリティ**
  * **IP アドレス制限ミドルウェア:** 許可外の IP アドレスからのアクセスには `403 Forbidden` を返却します。
  * **パストラバーサル対策:** `works/` ルート外への参照・不正ファイル名・非画像アップロードを厳格にブロックします。

---

## ディレクトリ構成

```text
pictureview/
├── app/
│   ├── main.py                # FastAPI アプリ本体・APIルーティング
│   ├── schemas.py             # APIリクエスト・レスポンスのPydanticモデル
│   ├── config.py              # 設定読み込み（環境変数 / config.json）
│   ├── middleware.py          # IPアドレス制限ミドルウェア
│   ├── errors.py              # アプリ共通のエラー定義（HTTPステータスに対応）
│   ├── paths.py               # パストラバーサル対策・対応画像形式・自然順ソート
│   ├── metadata.py            # meta.json の読み書き・実ファイルとの同期
│   ├── works.py               # 作品の一覧・詳細・並び順更新
│   └── uploads.py             # アップロード画像の検証・保存
├── static/
│   ├── index.html             # 3画面SPA（共通ハンバーガーメニュー）
│   ├── styles.css             # モバイルファースト・ダークテーマCSS
│   └── js/                    # ESモジュール（ビルド不要）
│       ├── main.js            # エントリーポイント・画面切り替え
│       ├── navigation.js      # ハッシュURLの生成・解析
│       ├── store.js           # 画面間で共有する状態
│       ├── api.js             # バックエンドAPI呼び出し
│       ├── shell.js           # ヘッダー・メニュー・トースト通知
│       ├── dom.js             # DOM生成ヘルパー・アイコン
│       └── views/
│           ├── works.js       # ① 作品一覧画面
│           ├── viewer.js      # ② 縦スクロールビューアー画面
│           ├── editor.js      # ③ 画像編集画面
│           └── reorder.js     # ドラッグ／タッチでの並び替え
├── works/                     # 作品データルート（サブフォルダ = 1作品）
├── scripts/
│   ├── common.sh              # 起動スクリプト共通ヘルパー（ローカルIP検出など）
│   └── create_dummy_data.py   # 動作確認用サンプル作品生成スクリプト
├── tests/
│   ├── test_api.py            # API・セキュリティ自動テスト
│   └── test_storage_rules.py  # meta.json復旧・エラー応答・設定優先順位のテスト
├── pyproject.toml             # pytest設定（pythonpathなど）
├── config.json.example        # 設定ファイルサンプル
├── requirements.txt           # Python 依存パッケージ
├── start.sh                   # macOS用ワンコマンド起動スクリプト
├── install_service.sh         # macOS用 常時起動（launchd）登録スクリプト
├── uninstall_service.sh       # macOS用 常時起動（launchd）解除スクリプト
└── README.md
```

---

## 環境構築

### macOS（MacBook Air）

```bash
# 1. 仮想環境の作成と有効化
python3 -m venv .venv
source .venv/bin/activate

# 2. 依存パッケージのインストール
pip install -r requirements.txt

# 3. 起動スクリプトに実行権限を付与（初回のみ）
chmod +x start.sh
```

### Windows（PowerShell）

```powershell
# 1. 仮想環境の作成と有効化
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 依存パッケージのインストール
pip install -r requirements.txt
```

---

## サーバーの起動とアクセス方法

### macOS（推奨：`start.sh`）

```bash
./start.sh
```

起動するとターミナルに Mac のローカル IP アドレスとアクセス用 URL が表示されます。

```text
============================================================
  PictureView ローカルWeb画像ビューアー 起動
============================================================
  このPCからアクセス   : http://127.0.0.1:8000
  スマホ・タブレット用 : http://192.168.x.x:8000
  停止方法             : Ctrl + C
============================================================
```

同一 Wi-Fi に接続したスマートフォン・タブレットのブラウザで `http://192.168.x.x:8000` を開いてください。  
ポート番号を変更したい場合は `PORT=8080 ./start.sh` のように指定できます。

### Windows / 手動起動

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

> **macOS ファイアウォールに関する注意:** 初回起動時に「受信ネットワーク接続を許可しますか？」と表示された場合は「許可」を選択してください。

### macOS で常時起動する（バックグラウンド自動起動 / `launchd`）

毎回ターミナルを開かずに Mac ログイン時に自動起動・常駐させたい場合は、付属の `install_service.sh` を実行します。

```bash
# 実行権限を付与（初回のみ）
chmod +x install_service.sh uninstall_service.sh

# 常時起動サービスを登録・即時起動
./install_service.sh
```

ポート番号や許可 IP を指定して登録することもできます（再実行すると設定を上書き再起動します）。

```bash
PORT=8080 ALLOWED_IPS="127.0.0.1,::1,192.168.1.25" ./install_service.sh
```

* **ログ確認:** `tail -f logs/server.out.log logs/server.err.log`
* **常時起動の停止・解除:** `./uninstall_service.sh`
* **運用のコツ:**
  * スリープ中はアクセスできないため、「システム設定 → バッテリー → オプション → **電源アダプタ使用時にディスプレイがオフのときに自動でスリープさせない**」をオンにすると安定します。
  * Wi-Fi ルーターで Mac のローカル IP を固定（DHCP 予約）しておくと、スマホのブックマーク URL が変わらなくなります。

---

## 作品の追加方法と `meta.json` 仕様

`works/` 配下に任意のフォルダを作成し、対応画像（`.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`）を配置するだけで作品として認識されます。

```text
works/
├── 作品A/
│   ├── meta.json        # 自動生成・自動同期
│   ├── 01.jpg
│   ├── 02.png
│   └── 10.webp
└── 作品B/
    ├── 1.jpg
    └── 2.jpg
```

`meta.json` を手で編集する場合の文字コードは UTF-8 を推奨します（BOM 付き UTF-8・UTF-16・Shift_JIS（CP932）も読み込めます）。読み取れない場合は、フォルダ名と自然順で作り直されます。

### 動作確認用ダミーデータの再生成

```bash
python3 scripts/create_dummy_data.py
```

---

## セキュリティ・IPアドレス制限の設定方法

### デフォルト設定
初期状態では、ローカルホストおよび RFC1918 プライベート IP 帯からのアクセスのみ許可されます。

* `127.0.0.1/32`
* `::1/128`
* `192.168.0.0/16`
* `10.0.0.0/8`
* `172.16.0.0/12`

### 方法 1: 環境変数で指定する（最優先）

特定の端末 IP だけに制限したい場合は `ALLOWED_IPS` をカンマ区切りで指定します（指定時はデフォルト帯域を上書きします）。

```bash
# 例: Mac自身と自分のスマホ(192.168.1.25)のみ許可
ALLOWED_IPS="127.0.0.1,::1,192.168.1.25" ./start.sh
```

デフォルト許可帯域を維持したまま個別 IP を追加したい場合は `EXTRA_ALLOWED_IPS` を使用します。

```bash
EXTRA_ALLOWED_IPS="100.64.0.10" ./start.sh
```

### 方法 2: `config.json` で管理する

`config.json.example` をコピーして `config.json` を作成し、編集してください。

```bash
cp config.json.example config.json
```

```json
{
  "works_dir": "works",
  "allowed_ips": [
    "127.0.0.1/32",
    "::1/128",
    "192.168.1.25/32"
  ],
  "extra_allowed_ips": [],
  "max_upload_size_mb": 50
}
```

> その他の環境変数: `PICTUREVIEW_WORKS_DIR`（作品ルート変更）、`PICTUREVIEW_CONFIG`（設定ファイルパス変更）、`MAX_UPLOAD_SIZE_MB`（1ファイル上限MB）

---

## API 一覧

| メソッド | エンドポイント | 内容 |
| :--- | :--- | :--- |
| `GET` | `/api/health` | ヘルスチェック |
| `GET` | `/api/works` | 作品一覧とメタ情報（タイトル・サムネイル・枚数）を取得 |
| `GET` | `/api/works/{work_id}` | 指定作品のソート済み画像リストを取得 |
| `GET` | `/images/{work_id}/{filename}` | 画像ファイルを配信 |
| `PUT` | `/api/works/{work_id}/order` | 画像の表示順・タイトルを更新して `meta.json` に保存 |
| `POST` | `/api/works/{work_id}/upload` | 画像ファイルをアップロードして `meta.json` に追記 |

---

## テストの実行

```bash
# macOS
.venv/bin/pytest -v

# Windows
.\.venv\Scripts\python.exe -m pytest -v
```
