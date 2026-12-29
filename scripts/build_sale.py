#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""0円・激安Kindle積ん読セールまとめ（/kindle-sale/）— 静的サイト生成スクリプト。

使い方:
    python3 scripts/build_sale.py

入力:
    data/sale_books.json     … 掲載本データ（更新はここだけ触ればOK）
    scripts/sale_template.html … HTMLテンプレート（%%TOKEN%% を置換）
出力:
    kindle-sale/index.html   … https://jitan-lab-lab.github.io/kindle-sale/

既存の `scripts/build.py`（まとめ買い黒字チェックリスト）とは独立しています。
"""
from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "sale_books.json"
TEMPLATE_PATH = ROOT / "scripts" / "sale_template.html"
OUT_PATH = ROOT / "kindle-sale" / "index.html"

AMAZON_DP = "https://www.amazon.co.jp/dp/{asin}?tag={tag}"
ASIN_RE = re.compile(r"^[A-Z0-9]{10}$")


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def yen(n: int) -> str:
    return f"{int(n):,}"


def kind_class(kind: str) -> str:
    return "novel" if kind == "小説" else "comic"


def book_html(rank: int, b: dict, tag: str) -> str:
    asin = esc(b["asin"])
    title = esc(b["title"])
    url = esc(AMAZON_DP.format(asin=asin, tag=tag))
    kind = esc(b["kind"])
    kcls = kind_class(b["kind"])
    label = esc(b["label"])
    author = esc(b["author"])
    rating = esc(b["rating"])
    reviews = f"{int(b['reviews']):,}"
    paper = yen(int(b["paper_price"]))
    blurb = esc(b["blurb"])
    return f"""      <li class="sale-book" id="book-{asin}">
        <div class="sale-book-main">
          <div class="sale-book-top">
            <span class="rank">{rank}</span>
            <span class="sale-kind sale-kind-{kcls}">{kind}</span>
            <span class="sale-label">{label}</span>
          </div>
          <h3 class="sale-book-title"><a href="{url}" target="_blank" rel="nofollow sponsored noopener">{title}</a></h3>
          <p class="sale-book-author">{author}</p>
          <p class="sale-book-rating"><span class="star" aria-hidden="true">★</span> {rating}<span class="sale-book-reviews">（{reviews}件のレビュー）</span></p>
          <p class="sale-book-blurb">{blurb}</p>
          <p class="sale-book-price"><span class="sale-zero">Kindle版 ￥0</span><span class="sale-was">紙の本 ￥{paper}</span></p>
        </div>
        <a class="btn-amazon-sm sale-book-btn" href="{url}" target="_blank" rel="nofollow sponsored noopener" aria-label="「{title}」をAmazonで見る（Kindle版 0円）">Amazonで見る</a>
      </li>"""


def build() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    tag = data["associate_tag"]
    books = data["books"]
    sale = data["sale"]

    for b in books:
        if not ASIN_RE.match(b["asin"]):
            raise SystemExit(f"ASINの形式が不正です: {b['asin']}")
        if int(b["paper_price"]) <= 0:
            raise SystemExit(f"paper_price が不正です: {b['asin']}")

    novels = sorted((b for b in books if b["kind"] == "小説"), key=lambda b: -int(b["reviews"]))
    comics = sorted((b for b in books if b["kind"] != "小説"), key=lambda b: -int(b["reviews"]))

    paper_total = sum(int(b["paper_price"]) for b in books)

    novel_items = "\n".join(book_html(i, b, tag) for i, b in enumerate(novels, 1))
    comic_items = "\n".join(book_html(i, b, tag) for i, b in enumerate(comics, 1))

    updated_iso = str(data["updated_at"])
    try:
        updated_label = date.fromisoformat(updated_iso).strftime("%Y/%m/%d")
    except ValueError:
        updated_label = updated_iso.replace("-", "/")

    n = len(books)
    site_name = data.get("site_name", "時短買い物ラボ")
    contact_email = data.get("contact_email", "")

    title = (
        f"0円・激安Kindle積ん読セールまとめ｜{sale['publisher']}の人気作{n}冊がぜんぶ0円"
        f"（{updated_label}時点）｜{site_name}"
    )
    desc = (
        f"{updated_label}時点でAmazon.co.jpの商品ページを確認し、実際に0円で購入できた"
        f"Kindle本{n}冊（小説{len(novels)}冊・マンガ{len(comics)}冊）を人気順にまとめました。"
        f"紙の本なら合計{yen(paper_total)}円分。0円セールは予告なく終了するので、気になる本はお早めに。"
    )

    tokens = {
        "TITLE": esc(title),
        "DESC": esc(desc),
        "CANONICAL": "https://jitan-lab-lab.github.io/kindle-sale/",
        "UPDATED_ISO": esc(updated_iso),
        "UPDATED_LABEL": esc(updated_label),
        "CHECKED_LABEL": esc(sale["checked_at"].replace("-", "/")),
        "PUBLISHER": esc(sale["publisher"]),
        "KICKER": esc(sale["headline_kicker"]),
        "LEAD": esc(sale["lead"]),
        "DEADLINE_NOTE": esc(sale["deadline_note"]),
        "NUM_BOOKS": str(n),
        "NUM_NOVELS": str(len(novels)),
        "NUM_COMICS": str(len(comics)),
        "PAPER_TOTAL": yen(paper_total),
        "NOVEL_ITEMS": novel_items,
        "COMIC_ITEMS": comic_items,
        "CONTACT_EMAIL": esc(contact_email),
        "ASSET_PREFIX": "../",
        "HOME": "../",
    }

    html_text = template
    for key, value in tokens.items():
        html_text = html_text.replace(f"%%{key}%%", value)
    leftover = re.findall(r"%%[A-Z0-9_]+%%", html_text)
    if leftover:
        raise SystemExit(f"未置換のトークンがあります: {sorted(set(leftover))}")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(html_text, encoding="utf-8")
    print(f"wrote {OUT_PATH.relative_to(ROOT)} ({len(html_text):,} chars)")
    print(f"掲載 {n}冊（小説 {len(novels)} / マンガ {len(comics)}） 紙の本の合計 {yen(paper_total)}円")


if __name__ == "__main__":
    build()
