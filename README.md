# 時短買い物ラボ — Kindleまとめ買い黒字チェックリスト

GitHub Pages で公開する静的ページです。

- 公開 URL: https://jitan-lab-lab.github.io/
- 別パスでも同じページ: https://jitan-lab-lab.github.io/kindle-kuroji/
- リポジトリ: https://github.com/jitan-lab-lab/jitan-lab-lab.github.io

## 構成

| パス | 役割 |
|---|---|
| `data/books.json` | **唯一のデータ源**。更新日・キャンペーン情報・掲載本（現在12冊）・予備本（現在5冊）・アソシエイトタグ・`addons`（Kindle+／Kindle端末の導線） |
| `scripts/template.html` | HTML テンプレート（`%%TOKEN%%` をビルド時に置換） |
| `scripts/build.py` | `data/books.json` + テンプレートから HTML を生成 |
| `index.html` | 生成物（トップページ）。編集しない |
| `kindle-kuroji/index.html` | 生成物（同じページ）。編集しない |
| `assets/style.css` | スタイル（スマホ優先・タップしやすい大きめのチェックボックスとボタン） |
| `assets/app.js` | チェックリストの進捗管理（`localStorage` 保存・リセット・「次はこれ」表示） |

## 更新手順（2時間ごとの自動更新にも使う）

1. `data/books.json` を書き換える
   - `updated_at` を `YYYY-MM-DD` で更新（ページの「最終更新」に反映）
   - `campaign` の `week_label` / `deadline_label` なども必要に応じて更新
   - `books` は **並び順がそのまま購入順**（上からカード払いが少なくなる順、最大15冊）
   - `spares` は差し替え用（現在5冊）
2. ビルドする
   ```sh
   python3 scripts/build.py
   ```
3. コミット＆プッシュする
   ```sh
   git add -A && git commit -m "books.json更新 $(date +%F\ %H:%M)" && git push
   ```

ビルド時に自動計算されるもの（JSON には書かない）:

- 支払額の合計・1冊ごとのポイント合計・上乗せ率（4〜7冊5%、8〜11冊10%、12〜15冊15%）と上乗せポイント
- 合計で戻るポイント・差し引き（実質プラス）
- 表示モードの自動切替：`net >= 0` なら従来の「黒字チェックリスト」、`net < 0` かつ還元率95%以上なら「現在はこれで、ほぼタダで本が積める！」のほぼタダ表示（実質負担・1冊あたりの目安付き）、0冊なら待機中表示
- 上から順に買ったときのカード払い目安・最後に残るポイント
- 上から12冊を選んだ場合の数字
- 各冊の還元率（1冊ごとのポイント ÷ 価格）
- `addons` の「Kindle+・Kindle端末」セクション（`#more-reading`）のHTML。`addons` は2時間ごとの自動更新では書き換えず、**消さずに残す**（消えていると `build.py` がエラーで止まる）

## チェックリストの保存キー

`localStorage` のキーは `kl-kindle-matome-2026w1`（ASIN ごとに `true` を保存）。
週が変わって新しいキャンペーンに切り替えるときは、`assets/app.js` の `KEY` を変える。

## データ JSON の形

```json
{
  "updated_at": "2026-12-16",
  "associate_tag": "bohemian0c-22",
  "site_name": "時短買い物ラボ",
  "contact_email": "ono.muse.bon@gmail.com",
  "campaign": {
    "name": "Kindle本 冬の読書応援まとめ買いキャンペーン",
    "week_label": "第1週",
    "deadline_label": "12月17日（木）23:59",
    "period_label": "2026年12月11日(金)0:00〜2027年1月14日(木)23:59",
    "week_rule": "金曜0:00〜木曜23:59の1週間ごと・全5回",
    "tier_rule": "同じ週に4〜7冊で5%、8〜11冊で10%、12〜15冊で15%",
    "point_type": "期間限定ポイント。有効期限は「付与された月の翌月末」（12月付与分は2027年1月31日まで）",
    "award_timing": "1冊ごとのポイントは購入ごと、15%の上乗せ分は週が終わってから",
    "venue_url": "https://www.amazon.co.jp/amz-books/hko-multibuy?campaignType=Multibuy"
  },
  "books": [
    { "asin": "B0CN8ZDD59", "title": "…", "price": 499, "points": 498 }
  ],
  "spares": [
    { "asin": "B00UV3TNTA", "title": "…", "price": 1485, "points": 1357 },
    { "asin": "B0CWJ3TT4G", "title": "柔軟なリーダーシップ FLEX", "price": 2277, "points": 2117, "flag": "対象バッジ要確認" }
  ],
  "addons": {
    "kindle_plus": {
      "name": "Kindle+（旧Kindle Unlimited）",
      "heading": "まずは無料で試したい人向け：Kindle+（旧Kindle Unlimited）",
      "price": 980,
      "trial": "初回30日間無料体験（終了後は月額980円で自動更新）",
      "description": "月額980円（税込）で対象の本・マンガ・雑誌が読み放題、同時20冊まで。",
      "points": ["…"],
      "url": "https://www.amazon.co.jp/kindle-dbs/hz/signup?tag=bohemian0c-22",
      "button": "Kindle+をAmazonで見る"
    },
    "devices": {
      "heading": "スマホだと目が疲れる…という人向け：Kindle端末",
      "intro": "…",
      "note": "価格・ポイントは2026年12月18日時点…",
      "items": [
        { "name": "Kindle 16GB", "asin": "B0G4SL3W21", "price": 29980, "points": 300, "note": "6インチ・シリーズ最軽量" }
      ]
    }
  }
}
```

## ローカル確認

```sh
python3 scripts/build.py
python3 -m http.server 8765
# http://127.0.0.1:8765/ と http://127.0.0.1:8765/kindle-kuroji/ を開く
```
