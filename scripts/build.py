#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kindleまとめ買い黒字チェックリスト — 静的サイト生成スクリプト。

使い方:
    python3 scripts/build.py

入力:
    data/books.json      … 書籍データ（更新はここだけ触ればOK）
    scripts/template.html … HTMLテンプレート（%%TOKEN%% を置換）
出力:
    index.html             … トップページ（https://jitan-lab-lab.github.io/）
    kindle-kuroji/index.html … 同じページ（/kindle-kuroji/ でも開けるように）

2時間ごとの自動更新では、data/books.json の updated_at / campaign / books を
書き換えてから、このスクリプトを実行してコミット・プッシュする。
"""
from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "books.json"
TEMPLATE_PATH = ROOT / "scripts" / "template.html"
OUTPUTS = [
    (ROOT / "index.html", "", "./"),
    (ROOT / "kindle-kuroji" / "index.html", "../", "../"),
]

AMAZON_DP = "https://www.amazon.co.jp/dp/{asin}?tag={tag}"


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def yen(n: int) -> str:
    return f"{int(n):,}"


def pct(price: int, points: int) -> str:
    if not price:
        return "0.0%"
    return f"{points / price * 100:.1f}%"


def bonus_rate_for(count: int) -> int:
    """同じ週の冊数に応じた上乗せ率（4〜7冊5%、8〜11冊10%、12〜15冊15%）。"""
    if count >= 12:
        return 15
    if count >= 8:
        return 10
    if count >= 4:
        return 5
    return 0


ALMOST_FREE_THRESHOLD_PCT = 95.0  # 還元率がこれ以上なら「ほぼタダ」表示に切り替える


def per_book_label_for(burden: int, count: int) -> str:
    """実質負担を冊数で割った1冊あたりの目安表記。"""
    if burden <= 0 or not count:
        return "0円"
    per = burden / count
    if per < 1:
        return "1円未満"
    return f"約{int(round(per))}円"


def simulate_card_payments(books: list[dict]) -> list[dict]:
    """手持ち0ptから上から順に買ったときのカード払いを計算する。"""
    purse = 0
    card_total = 0
    rows = []
    for i, b in enumerate(books, 1):
        price = int(b["price"])
        points = int(b["points"])
        card = max(0, price - purse)
        card_total += card
        purse = max(0, purse - price) + points
        rows.append({
            "rank": i,
            "book": b,
            "price": price,
            "points": points,
            "card": card,
            "purse_after": purse,
        })
    return rows, card_total, purse


def book_html(row: dict, tag: str, is_next: bool) -> str:
    b = row["book"]
    asin = esc(b["asin"])
    title = esc(b["title"])
    price = row["price"]
    points = row["points"]
    card = row["card"]
    real = max(0, price - points)
    if card:
        card_html = f"<b>{yen(card)}円</b>"
    else:
        card_html = "<b>0円</b>（ポイントで払える）"
    url = esc(AMAZON_DP.format(asin=asin, tag=tag))
    cls = "book is-next" if is_next else "book"
    note = b.get("note")
    note_html = f'\n            <span class="book-note">※{esc(note)}</span>' if note else ""
    return f"""      <li class="{cls}" id="book-{asin}" data-asin="{asin}" data-rank="{row['rank']}" data-price="{price}" data-points="{points}" data-card="{card}">
        <label class="book-main" for="chk-{asin}">
          <input type="checkbox" class="chk" id="chk-{asin}" value="{asin}" aria-label="{title}を購入済みにする">
          <span class="book-info">
            <span class="book-top">
              <span class="rank">購入順 {row['rank']}</span>
              <span class="next-badge">次はこれ</span>
              <span class="checked-badge">✓ 購入済み</span>
            </span>
            <span class="book-title">{title}</span>{note_html}
            <span class="book-price"><b>{yen(price)}円</b><span class="arrow" aria-hidden="true">→</span><b>{yen(points)}pt</b><span class="rate">還元率 {pct(price, points)}</span></span>
            <span class="book-pay">カード払い目安 {card_html}<span class="book-net">実質 {yen(real)}円</span></span>
          </span>
        </label>
        <a class="btn-amazon-sm" href="{url}" target="_blank" rel="nofollow sponsored noopener" aria-label="「{title}」をAmazonで見る">Amazonで見る</a>
      </li>"""


def spare_html(i: int, b: dict, tag: str) -> str:
    asin = esc(b["asin"])
    title = esc(b["title"])
    price = int(b["price"])
    points = int(b["points"])
    url = esc(AMAZON_DP.format(asin=asin, tag=tag))
    flag = b.get("flag")
    flag_html = f'<span class="spare-flag">{esc(flag)}</span>' if flag else ""
    return f"""      <li class="spare">
        <div class="spare-info">
          <span class="spare-rank">予備{i}</span><a class="spare-title" href="{url}" target="_blank" rel="nofollow sponsored noopener">{title}</a>{flag_html}
          <span class="spare-meta"><b>{yen(price)}円</b> → <b>{yen(points)}pt</b>（{pct(price, points)}）</span>
        </div>
        <a class="btn-amazon-sm" href="{url}" target="_blank" rel="nofollow sponsored noopener" aria-label="「{title}」をAmazonで見る">Amazonで見る</a>
      </li>"""


def addon_url(url: str, tag: str) -> str:
    if "tag=" in url:
        return url
    sep = "&" if "?" in url else "?"
    return f"{url}{sep}tag={tag}"


def device_row_html(d: dict, tag: str) -> str:
    asin = esc(d["asin"])
    name = esc(d["name"])
    url = esc(AMAZON_DP.format(asin=asin, tag=tag))
    price = int(d["price"])
    points = int(d["points"])
    return f"""            <tr>
              <th scope="row">{name}</th>
              <td class="addon-price" data-label="価格">{yen(price)}円</td>
              <td class="addon-points" data-label="ポイント">{yen(points)}pt<span>（{pct(price, points)}）</span></td>
              <td class="addon-note" data-label="ひとこと">{esc(d['note'])}</td>
              <td class="addon-link"><a class="btn-amazon-sm" href="{url}" target="_blank" rel="nofollow sponsored noopener" aria-label="「{name}」をAmazonで見る">Amazonで見る</a></td>
            </tr>"""


def addons_html(data: dict, tag: str) -> str:
    """まとめセクションの直後に置く「Kindle+・Kindle端末」枠を生成する。

    2時間ごとの自動更新は books.json の updated_at / campaign / books / spares を
    書き換える。addons はここでは触らない。もし addons が消えていたら止まる。
    """
    addons = data.get("addons")
    if not addons:
        raise SystemExit(
            "books.json に addons がありません（Kindle+・Kindle端末の枠は addons から生成します。消さずに残してください）"
        )
    kp = addons["kindle_plus"]
    dv = addons["devices"]
    kp_url = esc(addon_url(kp["url"], tag))
    kp_points = "".join(f"\n            <li>{esc(p)}</li>" for p in kp.get("points", []))
    device_rows = "\n".join(device_row_html(d, tag) for d in dv["items"])
    return f"""  <section class="section" id="more-reading" aria-labelledby="more-reading-h">
    <div class="sec-head">
      <span class="sec-icon" aria-hidden="true">📖</span>
      <h2 id="more-reading-h">もっと読むなら：Kindle+とKindle端末</h2>
    </div>
    <p class="sec-lead">まとめ買いのついでにどうぞ。まずは無料で試したい人向けの読み放題と、手元に置いた本を快適に読むための専用端末を紹介します。</p>

    <div class="addon-grid">
      <article class="addon-card" id="addon-kindle-plus">
        <h3>{esc(kp['heading'])}</h3>
        <p class="addon-desc">{esc(kp['description'])}<br><strong>{esc(kp['trial'])}</strong></p>
        <ul class="addon-points">{kp_points}
        </ul>
        <a class="btn btn-amazon addon-btn" href="{kp_url}" target="_blank" rel="nofollow sponsored noopener">{esc(kp.get('button', 'Amazonで見る'))}</a>
      </article>
    </div>

    <div class="addon-block" id="addon-devices">
      <h3>{esc(dv['heading'])}</h3>
      <p>{esc(dv['intro'])}</p>
      <div class="addon-table-wrap">
        <table class="addon-table">
          <thead>
            <tr><th scope="col">機種</th><th scope="col">価格</th><th scope="col">ポイント</th><th scope="col">ひとこと</th><th scope="col"><span class="sr-only">Amazonリンク</span></th></tr>
          </thead>
          <tbody>
{device_rows}
          </tbody>
        </table>
      </div>
      <p class="fineprint">※{esc(dv['note'])}</p>
    </div>
  </section>"""


def pay_row_html(row: dict) -> str:
    b = row["book"]
    card = row["card"]
    pay = "0円（ポイントで払える）" if card == 0 else f"{yen(card)}円"
    zero = " is-zero" if card == 0 else ""
    return f"""          <tr>
            <td>{row['rank']}</td>
            <td class="t-book" data-label="本">{esc(b['title'])}</td>
            <td data-label="価格">{yen(row['price'])}円</td>
            <td data-label="付くポイント">{yen(row['points'])}pt</td>
            <td class="t-card{zero}" data-label="カード払い">{pay}</td>
          </tr>"""


def build() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    books = data["books"]
    spares = data["spares"]
    tag = data["associate_tag"]
    n = len(books)
    if n > 15:
        raise SystemExit(f"books は最大15冊です（現在 {n} 冊）")

    total_price = sum(int(b["price"]) for b in books)
    total_points = sum(int(b["points"]) for b in books)
    rate = bonus_rate_for(n)
    bonus = int(total_price * rate / 100)
    total_return = total_points + bonus
    net = total_return - total_price
    return_pct = (total_return / total_price * 100.0) if total_price else 0.0
    return_pct_label = f"{return_pct:.1f}%"
    burden = max(0, -net)
    per_book = (burden / n) if n else 0.0
    per_book_label = per_book_label_for(burden, n)

    # 冊数調整の1円本（note付き）は還元率の集計・最低還元率ラインから外す
    adjust_books = [b for b in books if b.get("note")]

    # 掲載本の還元率の内訳（例: 91%×1冊＋84%×4冊＋83%×7冊）
    rate_counts: dict[int, int] = {}
    for b in books:
        if b.get("note"):
            continue
        price_b = int(b["price"])
        points_b = int(b["points"])
        rate_b = int(round(points_b / price_b * 100)) if price_b else 0
        rate_counts[rate_b] = rate_counts.get(rate_b, 0) + 1
    rate_summary = "＋".join(f"{r}%×{c}冊" for r, c in sorted(rate_counts.items(), reverse=True))
    if adjust_books:
        rate_summary += f"＋1円調整本{len(adjust_books)}冊"

    rows, card_total, last_purse = simulate_card_payments(books)

    # 上から12冊を選んだ場合（12冊でも15%の段）
    top12 = books[:12]
    p12 = sum(int(b["price"]) for b in top12)
    pt12 = sum(int(b["points"]) for b in top12)
    b12 = int(p12 * bonus_rate_for(len(top12)) / 100)
    r12 = pt12 + b12
    net12 = r12 - p12
    net12_round = int(round(net12, -1)) if net12 >= 10 else net12
    pct12 = (r12 / p12 * 100.0) if p12 else 0.0
    pct12_label = f"{pct12:.1f}%"
    burden12 = max(0, -net12)
    per_book12_label = per_book_label_for(burden12, len(top12))

    # 表示モード:
    #   empty       … 0冊（待機中）
    #   profit      … net >= 0（実質プラス・黒字）
    #   almost_free … net < 0 かつ還元率95%以上（「ほぼタダ」版・赤字表現は出さない）
    #   deficit     … net < 0 かつ還元率95%未満（念のための正直表示）
    if n == 0:
        mode = "empty"
    elif net >= 0:
        mode = "profit"
    elif return_pct >= ALMOST_FREE_THRESHOLD_PCT:
        mode = "almost_free"
    else:
        mode = "deficit"

    updated_iso = str(data["updated_at"])
    try:
        updated_label = date.fromisoformat(updated_iso).strftime("%Y/%m/%d")
    except ValueError:
        updated_label = updated_iso.replace("-", "/")

    camp = data["campaign"]
    venue_url = camp["venue_url"]
    sep = "&" if "?" in venue_url else "?"
    venue_url_with_tag = f"{venue_url}{sep}tag={tag}"

    site_name = data.get("site_name", "時短買い物ラボ")
    contact_email = data.get("contact_email", "")

    if mode == "empty":
        title = f"Kindleまとめ買い 黒字チェックリスト｜高還元セール終了・次回待機中（{updated_label}更新）｜{site_name}"
        desc = (
            "Kindle本まとめ買いキャンペーン第2週の高還元（85%以上）対象本は終了しました。"
            "新しい対象本が出次第リストを更新します。"
        )
        status_banner = """  <section class="pr-note" style="background:#fff7ed;border:2px solid #ea580c;color:#9a3412;padding:16px;border-radius:12px;margin:16px 0;" role="alert">
    <p style="margin:0 0 8px;font-weight:700;font-size:1.05em;">⚠️ 第2週の高還元対象本（85%以上）は終了しました</p>
    <p style="margin:0;line-height:1.6;">2026年12月19日現在、掲載していた15冊はすべて還元率が50%以下に下がり（伊集院月丸シリーズは50%、その他は1〜9%）、予備の6冊も通常還元（1%）に終了したため、誤購入を防ぐ目的でリストを一旦非公開にしています。<br>第2週（<strong>2026年12月24日 23:59まで</strong>）中に高還元本が出次第、リストを更新します。</p>
  </section>"""
    elif mode == "profit":
        title = (
            f"Kindleまとめ買い 黒字チェックリスト｜{n}冊で実質+{yen(net)}pt"
            f"・{updated_label}更新｜{site_name}"
        )
        adjust_label = f"高還元{n - len(adjust_books)}冊＋1円調整本{len(adjust_books)}冊" if adjust_books else f"高還元{n}冊"
        desc = (
            f"Kindle本まとめ買いキャンペーン、{updated_label}時点の{adjust_label}チェックリスト。"
            f"{yen(total_price)}円で{yen(total_return)}pt戻り実質+{yen(net)}pt。"
            f"手持ち0ptでもカード払い約{yen(card_total)}円。"
            "タップで購入済みを管理できます（PR）。"
        )
        status_banner = ""
    elif mode == "almost_free":
        title = (
            f"Kindleまとめ買いチェックリスト｜現在はこれで、ほぼタダで本が積める！"
            f"{n}冊で実質負担{yen(burden)}円（{return_pct_label}還元）・{updated_label}更新｜{site_name}"
        )
        desc = (
            f"Kindle本まとめ買いキャンペーン、{updated_label}時点の高還元{n}冊チェックリスト。"
            f"合計{yen(total_price)}円 → 還元{yen(total_return)}pt（{return_pct_label}）／"
            f"実質負担{yen(burden)}円・1冊あたり{per_book_label}！"
            f"手持ち0ptでもカード払い約{yen(card_total)}円。"
            "タップで購入済みを管理できます（PR）。"
        )
        status_banner = (
            '  <section class="pr-note" style="background:#ecfdf5;border:2px solid #059669;color:#065f46;padding:16px;border-radius:12px;margin:16px 0;" role="note">\n'
            '    <p style="margin:0 0 8px;font-weight:800;font-size:1.08em;">✨ 現在はこれで、ほぼタダで本が積める！</p>\n'
            '    <p style="margin:0;line-height:1.7;">'
            f'{esc(updated_label)}時点のAmazon実測で、高還元が残っていたのは{n}冊（{esc(rate_summary)}）。'
            f'まとめ買いの上乗せ{rate}%を入れると<strong>合計{yen(total_price)}円 → 還元{yen(total_return)}pt（{return_pct_label}）</strong>、'
            f'<strong>実質負担{yen(burden)}円・1冊あたり{per_book_label}</strong>で、ほぼタダで本が積めます。'
            '今の高還元本だけでこの数字なので、十分おトクです。</p>\n'
            '  </section>'
        )
    else:  # deficit
        title = (
            f"Kindleまとめ買いチェックリスト｜{n}冊で{yen(total_return)}pt還元"
            f"・{updated_label}更新｜{site_name}"
        )
        desc = (
            f"Kindle本まとめ買いキャンペーン、{updated_label}時点の高還元{n}冊チェックリスト。"
            f"{yen(total_price)}円で{yen(total_return)}pt戻り（還元率{return_pct_label}）。"
            f"手持ち0ptでもカード払い約{yen(card_total)}円。"
            "タップで購入済みを管理できます（PR）。"
        )
        status_banner = ""

    # ---- モードごとの見出し・バナー・サマリー文言 ----
    if mode in ("empty", "profit"):
        hero_title = 'Kindleまとめ買い<br><span class="hero-em">黒字チェックリスト</span>'
        hero_net = f'<p class="hero-net"><span>差し引き</span><b>実質 +{yen(net)}pt</b></p>'
        hero_sub = f'<p class="hero-sub">手持ち<strong>0pt</strong>でもカード払い<strong>約{yen(card_total)}円</strong>で回せます</p>'
        if mode == "empty":
            checklist_note = (
                "※第2週は、高還元が残っているのが<strong>マンガの続き巻</strong>中心でした（小説・実用書の90%台は12/16でほぼ終了）。"
                "そのぶんプラス幅は小さめです。読む予定のない巻まで無理にそろえる必要はありません。"
            )
            why_intro = f"{esc(updated_label)}時点で還元率が87〜90%の本を集めると、{n}冊でこうなります。"
        else:
            uniq_notes = list(dict.fromkeys(b["note"] for b in adjust_books))
            adjust_note = "".join(f"<br>※{esc(t)}" for t in uniq_notes)
            if len(adjust_books) > 1 and len(uniq_notes) == 1:
                adjust_note += f"（計{len(adjust_books)}冊）"
            checklist_note = (
                f"※{esc(updated_label)}時点の実測では、掲載{n}冊の還元率は{esc(rate_summary)}。"
                f"{n}冊の上乗せ{rate}%を入れると還元率は{return_pct_label}、差し引きで+{yen(net)}ptになります。"
                "読む予定のない巻まで無理にそろえる必要はありません。"
                f"{adjust_note}"
            )
            why_intro = f"{esc(updated_label)}時点で還元が残っていた本（{esc(rate_summary)}）を集めると、{n}冊でこうなります。"
        why_h = "なぜ黒字になるの？ 数字で見てみます"
        breakdown_net = f'<div class="breakdown-row breakdown-net"><span>差し引き</span><b>+{yen(net)}pt</b></div>'
        why_outro = (
            f"<p>支払った{yen(total_price)}円に対して{yen(total_return)}ptが戻る計算なので、差し引きで<strong>{yen(net)}pt分のプラス</strong>です。"
            "しかも、1冊ごとのポイントは購入のたびに付与されるので、戻ったポイントを次の1冊の購入に回していけます。</p>\n"
            f"    <p>還元率90%の本に15%が上乗せされると単純計算では105%、87%の本でも102%。これが「実質プラス」と言われている理由です。"
            f"ただしこの数字は{esc(updated_label)}時点の価格とポイントで計算したもので、<strong>ポイントは購入する瞬間の表示が優先</strong>されます。"
            "日によって、そして本によっては一日で還元率が変わるので、あくまで目安として見てください。</p>"
        )
        summary_head = f"合計（{n}冊の場合）"
        summary_net = f"差し引き+{yen(net)}pt"
        check_rate = f"{min(rate_counts) if rate_counts else 85}%"
    elif mode == "almost_free":
        hero_title = '現在はこれで、<br><span class="hero-em">ほぼタダで本が積める！</span>'
        hero_net = f'<p class="hero-net"><span>ほぼタダ</span><b>実質負担 {yen(burden)}円</b></p>'
        hero_sub = (
            f'<p class="hero-sub">合計<strong>{yen(total_price)}円</strong> → 還元<strong>{yen(total_return)}pt（{return_pct_label}）</strong>／'
            f'実質負担<strong>{yen(burden)}円</strong>・1冊あたり<strong>{per_book_label}</strong>！'
            f'手持ち<strong>0pt</strong>でもカード払い<strong>約{yen(card_total)}円</strong>で回せます</p>'
        )
        checklist_note = (
            f"※{esc(updated_label)}時点の実測では、掲載{n}冊の還元率は{esc(rate_summary)}。"
            f"{n}冊の上乗せ{rate}%を入れると還元率は{return_pct_label}、実質負担は{yen(burden)}円（1冊あたり{per_book_label}）まで下がり、"
            "ほぼタダで本が積めます。"
            "読む予定のない巻まで無理にそろえる必要はありません。"
        )
        why_h = "「ほぼタダ」になるカラクリ、数字で見てみます"
        why_intro = f"{esc(updated_label)}時点で還元が残っていた本（{esc(rate_summary)}）を集めると、{n}冊でこうなります。"
        breakdown_net = (
            f'<div class="breakdown-row breakdown-net"><span>実質負担</span>'
            f'<b>{yen(burden)}円（還元率{return_pct_label}）</b></div>'
        )
        why_outro = (
            f"<p>支払った{yen(total_price)}円に対して{yen(total_return)}ptが戻る計算なので、還元率は{return_pct_label}、"
            f"<strong>実質負担は{yen(burden)}円（1冊あたり{per_book_label}）</strong>。ほぼタダで{n}冊積めます。"
            "しかも、1冊ごとのポイントは購入のたびに付与されるので、戻ったポイントを次の1冊の購入に回していけます。</p>\n"
            "    <p>還元率84%の本に15%が上乗せされると単純計算で99%、91%の本なら106%になります。"
            f"今回は{n}冊の合計で{return_pct_label}まで戻ってくる計算です。ただしこの数字は{esc(updated_label)}時点の価格とポイントで計算したもので、"
            "<strong>ポイントは購入する瞬間の表示が優先</strong>されます。日によって、そして本によっては一日で還元率が変わるので、あくまで目安として見てください。</p>"
        )
        summary_head = f"現在はこれで、ほぼタダで本が積める！（{n}冊の場合）"
        summary_net = f"実質負担{yen(burden)}円・還元率{return_pct_label}・1冊あたり{per_book_label}"
        check_rate = f"{min(rate_counts) if rate_counts else 80}%"
    else:  # deficit
        hero_title = 'Kindleまとめ買い<br><span class="hero-em">チェックリスト</span>'
        hero_net = f'<p class="hero-net"><span>差し引き</span><b>実質 −{yen(burden)}pt</b></p>'
        hero_sub = f'<p class="hero-sub">手持ち<strong>0pt</strong>でもカード払い<strong>約{yen(card_total)}円</strong>で回せます</p>'
        checklist_note = (
            f"※{esc(updated_label)}時点の実測では、掲載{n}冊の還元率は{esc(rate_summary)}。"
            f"還元率は{return_pct_label}で、黒字には届いていません。買う直前に商品ページの数字を確かめてください。"
        )
        why_h = "数字で見てみます"
        why_intro = f"{esc(updated_label)}時点で還元が残っていた本（{esc(rate_summary)}）を集めると、{n}冊でこうなります。"
        breakdown_net = f'<div class="breakdown-row breakdown-net"><span>差し引き</span><b>−{yen(burden)}pt</b></div>'
        why_outro = (
            f"<p>支払った{yen(total_price)}円に対して{yen(total_return)}ptが戻る計算なので、還元率は{return_pct_label}、"
            f"差し引きで<strong>{yen(burden)}ptの自己負担</strong>です。"
            "1冊ごとのポイントは購入のたびに付与されるので、戻ったポイントを次の1冊の購入に回していけます。</p>\n"
            f"    <p>この数字は{esc(updated_label)}時点の価格とポイントで計算したもので、<strong>ポイントは購入する瞬間の表示が優先</strong>されます。"
            "日によって、そして本によっては一日で還元率が変わるので、あくまで目安として見てください。</p>"
        )
        summary_head = f"合計（{n}冊の場合）"
        summary_net = f"差し引き−{yen(burden)}pt"
        check_rate = "85%"

    if p12:
        if net12 >= 0:
            twelve_result = (
                f"支払額 約{yen(p12)}円 → 戻るポイント 約{yen(r12)}pt<br>"
                f"差し引き <strong>約 +{yen(net12_round)}pt</strong>"
            )
        elif pct12 >= ALMOST_FREE_THRESHOLD_PCT:
            twelve_result = (
                f"支払額 約{yen(p12)}円 → 戻るポイント 約{yen(r12)}pt（還元率{pct12_label}）<br>"
                f"実質負担 <strong>約{yen(burden12)}円（1冊あたり{per_book12_label}）</strong>"
            )
        else:
            twelve_result = (
                f"支払額 約{yen(p12)}円 → 戻るポイント 約{yen(r12)}pt（還元率{pct12_label}）<br>"
                f"差し引き <strong>−{yen(burden12)}pt</strong>"
            )
        twelve_label = f"掲載の{len(top12)}冊をそのまま選んだ場合" if n == len(top12) else "上から12冊を選んだ場合"
    else:
        twelve_result = "—"
        twelve_label = "上から12冊を選んだ場合"

    book_items = "\n".join(
        book_html(row, tag, is_next=(i == 0)) for i, row in enumerate(rows)
    ) if rows else '<li class="book" style="padding:16px;">現在、85%以上還元の対象本がないためリストを停止しています（第2週：12/24 23:59まで）。</li>'
    spare_items = "\n".join(
        spare_html(i, b, tag) for i, b in enumerate(spares, 1)
    ) if spares else '<li class="spare" style="padding:12px;">現在、条件を満たす予備本はありません。</li>'
    pay_rows = "\n".join(pay_row_html(row) for row in rows)

    tokens = {
        "TITLE": esc(title),
        "DESC": esc(desc),
        "STATUS_BANNER": status_banner,
        "MODE": mode,
        "UPDATED_ISO": esc(updated_iso),
        "UPDATED_LABEL": esc(updated_label),
        "VENUE_URL": esc(venue_url_with_tag),
        "NUM_BOOKS": str(n),
        "TOTAL_PRICE": yen(total_price),
        "TOTAL_POINTS": yen(total_points),
        "BONUS_RATE": str(rate),
        "BONUS": yen(bonus),
        "TOTAL_RETURN": yen(total_return),
        "NET": yen(net),
        "RETURN_PCT": esc(return_pct_label),
        "BURDEN": yen(burden),
        "PER_BOOK": esc(per_book_label),
        "HERO_TITLE": hero_title,
        "HERO_NET": hero_net,
        "HERO_SUB": hero_sub,
        "CHECKLIST_NOTE": checklist_note,
        "WHY_H": esc(why_h),
        "WHY_INTRO": why_intro,
        "BREAKDOWN_NET": breakdown_net,
        "WHY_OUTRO": why_outro,
        "SUMMARY_HEAD": esc(summary_head),
        "SUMMARY_NET": esc(summary_net),
        "CHECK_RATE": esc(check_rate),
        "CARD_TOTAL": yen(card_total),
        "LAST_PURSE": yen(last_purse),
        "BOOK_ITEMS": book_items,
        "SPARE_ITEMS": spare_items,
        "PAY_ROWS": pay_rows,
        "CAMPAIGN_NAME": esc(camp["name"]),
        "WEEK": esc(camp["week_label"]),
        "DEADLINE_LABEL": esc(camp["deadline_label"]),
        "PERIOD_LABEL": esc(camp["period_label"]),
        "WEEK_RULE": esc(camp["week_rule"]),
        "TIER_RULE": esc(camp["tier_rule"]),
        "POINT_TYPE": esc(camp["point_type"]),
        "AWARD_TIMING": esc(camp["award_timing"]),
        "TWELVE_PRICE": yen(p12),
        "TWELVE_RETURN": yen(r12),
        "TWELVE_NET": yen(net12_round),
        "TWELVE_LABEL": esc(twelve_label),
        "TWELVE_RESULT": twelve_result,
        "CONTACT_EMAIL": esc(contact_email),
        "ADDONS_HTML": addons_html(data, tag),
    }

    for out_path, asset_prefix, home in OUTPUTS:
        html_text = template
        for key, value in tokens.items():
            html_text = html_text.replace(f"%%{key}%%", value)
        html_text = html_text.replace("%%ASSET_PREFIX%%", asset_prefix)
        html_text = html_text.replace("%%HOME%%", home)
        leftover = re.findall(r"%%[A-Z0-9_]+%%", html_text)
        if leftover:
            raise SystemExit(f"未置換のトークンがあります: {sorted(set(leftover))}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(html_text, encoding="utf-8")
        print(f"wrote {out_path.relative_to(ROOT)} ({len(html_text):,} chars)")

    print(f"表示モード: {mode}")
    print(
        f"{n}冊 / 支払 {yen(total_price)}円 / 本ポイント {yen(total_points)}pt"
        f" / 上乗せ{rate}% {yen(bonus)}pt / 合計 {yen(total_return)}pt"
        f" / 差引 {'+' if net >= 0 else '-'}{yen(abs(net))}pt（還元率 {return_pct_label}）"
    )
    print(f"カード払い合計 {yen(card_total)}円 / 最後に残るポイント {yen(last_purse)}pt")
    if net12 >= 0:
        print(f"12冊の場合: 支払 {yen(p12)}円 / 戻る {yen(r12)}pt / 差引 +{yen(net12)}pt（約+{yen(net12_round)}pt）")
    else:
        print(f"12冊の場合: 支払 {yen(p12)}円 / 戻る {yen(r12)}pt / 実質負担 {yen(burden12)}円（還元率 {pct12_label}）")
    print(f"予備の本: {len(spares)}冊")


if __name__ == "__main__":
    build()
