"""Controlli di pubblicazione per il dossier Magistratura miseria e nobiltà."""

import json
from pathlib import Path

from bs4 import BeautifulSoup
from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SLUG = "article-geopolitica-politica-italiana-magistratura-miseria-nobilta.html"
URL = "https://unosguardosulluomo.github.io/" + SLUG
META = json.loads((ROOT / "editorial/magistratura-miseria-nobilta.json").read_text(encoding="utf-8"))
page = BeautifulSoup((ROOT / SLUG).read_text(encoding="utf-8"), "html.parser")
text = page.get_text(" ", strip=True)

assert page.h1.get_text(" ", strip=True) == "MAGISTRATURA: MISERIA E NOBILTÀ"
assert page.select_one(".article-deck").get_text(" ", strip=True) == META["deck"]
assert page.select_one(".article-lead").get_text(" ", strip=True) == META["lead"]
assert "Associazione Nazionale Magistrati (ANM)" in text
assert "Tribunale amministrativo regionale (TAR)" in text
assert "Il dissenso è registrato, ma reso politicamente muto" in text
assert "quasi 100.000 euro per posizione" in text
assert "Quando la magistratura associata diventa un soggetto politico" in text
assert "chi esercita un potere così grande non può pretendere privilegi economici" in text
assert len(page.select(".dossier-contents li")) == 10
assert len(page.select(".sources-list li")) == 12
assert not page.select(".sources a")
assert len(page.select(".related-dossiers a")) == 3
assert page.select_one(".dossier-series")
assert page.select_one('link[rel="canonical"]')["href"] == URL
assert page.select_one("article")["data-macro-topic"] == "Geopolitica"
assert page.select_one("article")["data-micro-topic"] == "Politica italiana"
assert all(image.get("width") and image.get("height") for image in page.select("img"))
assert page.select_one(".article-hero img").get("loading") != "lazy"
assert page.select_one(".article-inline-image img").get("loading") == "lazy"
assert all(
    figure.figcaption.get_text(" ", strip=True) == "Immagine prodotta da Uno Sguardo sull'Uomo"
    for figure in page.select("figure")
)

table = page.select_one("table.data-table")
assert table is not None
assert [cell.get_text(" ", strip=True) for cell in table.select("thead th")] == [
    "Periodo", "Arretrati", "A regime", "Totale",
]
assert len(table.select("tbody tr")) == 3
assert table.select("tbody tr")[-1].get_text(" ", strip=True) == "Totale 727 mln € 252 mln € 979 mln €"

schema = json.loads(page.select_one("script[data-seo-schema]").string)
article = next(node for node in schema["@graph"] if node.get("@type") == "NewsArticle")
assert article["datePublished"] == "2026-12-07"
assert article["dateModified"] == "2026-12-07"
assert article["articleSection"] == "Politica italiana"
assert article["headline"] == META["title"]
assert article["wordCount"] >= 4100
assert 45 <= len(META["seoTitle"]) <= 70
assert 110 <= len(META["description"]) <= 165

for image_name in (
    "assets/magistrati-palazzo-giustizia.webp",
    "assets/giustizia-documenti-finanza-aula.webp",
):
    with Image.open(ROOT / image_name) as image:
        assert image.size == (1672, 941)

for file_name in (
    "index.html",
    "indagini.html",
    "archivio-politica-italiana.html",
    "ricerca-indagini.html",
    "feed.xml",
    "sitemap.xml",
    "sitemap-articles.xml",
    "search-index.json",
):
    assert SLUG in (ROOT / file_name).read_text(encoding="utf-8"), file_name

for element in page.select("[href], [src]"):
    target = element.get("href") or element.get("src")
    if not target or target.startswith(("http://", "https://", "mailto:", "#", "/")):
        continue
    local = target.split("?", 1)[0].split("#", 1)[0]
    assert (ROOT / local).exists(), f"Risorsa locale mancante: {target}"

print("CONTROLLO DOSSIER MAGISTRATURA: OK")
