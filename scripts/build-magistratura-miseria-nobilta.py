"""Pubblica il dossier su magistratura, stipendi e campagna referendaria."""

from __future__ import annotations

import email.utils
import html
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from docx import Document
from docx.document import Document as DocumentObject
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph


ROOT = Path(__file__).resolve().parents[1]
SITE = "https://unosguardosulluomo.github.io/"
META_PATH = ROOT / "editorial" / "magistratura-miseria-nobilta.json"
D = json.loads(META_PATH.read_text(encoding="utf-8"))
URL = SITE + D["slug"]


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def anchor(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value.casefold())
    ascii_text = "".join(char for char in folded if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")


def blocks(parent):
    if not isinstance(parent, DocumentObject):
        raise TypeError("La fonte del dossier deve essere un documento DOCX")
    for child in parent.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, parent)
        elif isinstance(child, CT_Tbl):
            yield Table(child, parent)


def table_markup(table: Table) -> str:
    headers = [clean(cell.text) for cell in table.rows[0].cells]
    expected = ["Periodo", "Arretrati", "A regime", "Totale"]
    if headers != expected:
        raise RuntimeError(f"Tabella inattesa nel dossier: {headers}")
    head = "".join(f'<th scope="col">{esc(value)}</th>' for value in headers)
    rows = []
    for row in table.rows[1:]:
        cells = "".join(f"<td>{esc(clean(cell.text))}</td>" for cell in row.cells)
        rows.append(f"<tr>{cells}</tr>")
    return (
        '<div class="data-table-wrap" role="region" '
        'aria-label="Costo stimato del ricalcolo degli adeguamenti retributivi" tabindex="0">'
        '<table class="data-table"><caption>Costo stimato del ricalcolo degli adeguamenti retributivi</caption>'
        f'<thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'
    )


def extract_docx() -> tuple[str, str, str, list[str]]:
    """Convert the approved Word body without rewriting its editorial content."""
    doc = Document(ROOT / D["sourceDocx"])
    body: list[str] = []
    headings: list[tuple[str, str]] = []
    sources: list[str] = []
    lead = ""
    in_sources = False
    skip_caption = False
    body_started = False

    for block in blocks(doc):
        if isinstance(block, Table):
            if body_started and not in_sources:
                body.append(table_markup(block))
            continue

        paragraph = block
        text = clean(paragraph.text)
        has_drawing = bool(paragraph._p.xpath(".//w:drawing"))

        if not body_started:
            if text == D["lead"]:
                body_started = True
            else:
                continue

        if has_drawing:
            body.append(
                f'<figure class="article-inline-image"><img src="{esc(D["secondaryImage"])}" '
                f'width="{D["secondaryImageWidth"]}" height="{D["secondaryImageHeight"]}" '
                f'alt="{esc(D["secondaryImageAlt"])}" loading="lazy">'
                f'<figcaption>{esc(D["imageCaption"])}</figcaption></figure>'
            )
            skip_caption = True
            continue

        if skip_caption and text == D["imageCaption"]:
            skip_caption = False
            continue

        if paragraph.style.name == "Heading 1":
            if text.casefold() == "fonti":
                in_sources = True
            elif text:
                section_id = anchor(text)
                headings.append((section_id, text))
                body.append(f'<h2 id="{section_id}">{esc(text)}</h2>')
            continue

        if paragraph.style.name == "Heading 2" and text:
            section_id = anchor(text)
            body.append(f'<h3 id="{section_id}">{esc(text)}</h3>')
            continue

        if in_sources:
            if text:
                sources.append(text)
            continue

        if not text:
            continue

        if not lead:
            lead = text
            body.append(f'<p class="article-lead">{esc(text)}</p>')
        else:
            body.append(f'<p>{esc(text)}</p>')

    if lead != D["lead"]:
        raise RuntimeError("L’apertura estratta dal Word non coincide con i metadati editoriali")
    if not headings or not sources:
        raise RuntimeError("Titoli o fonti non estratti dal Word")
    toc = "".join(f'<li><a href="#{section_id}">{esc(label)}</a></li>' for section_id, label in headings)
    toc += '<li><a href="#fonti">Fonti</a></li>'
    body.insert(1, f'<details class="dossier-contents"><summary>In questo dossier</summary><ol>{toc}</ol></details>')
    return "".join(body), toc, lead, sources


body_html, _, _, sources = extract_docx()
tags = D["tags"]
word_count = len(re.findall(r"\b[\wÀ-ÖØ-öø-ÿ’'-]+\b", re.sub(r"<[^>]+>", " ", body_html)))
schema = {
    "@context": "https://schema.org",
    "@type": "NewsArticle",
    "headline": D["title"],
    "datePublished": D["datePublished"],
    "dateModified": D["dateModified"],
    "articleSection": D["category"],
    "wordCount": word_count,
}

page = f'''<!doctype html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="description" content="{esc(D['description'])}">
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="UNO SGUARDO SULL'UOMO">
  <meta property="og:title" content="{esc(D['ogTitle'])}">
  <meta property="og:description" content="{esc(D['description'])}">
  <meta property="og:url" content="{URL}">
  <meta property="og:image" content="{SITE + D['image']}">
  <meta property="og:image:alt" content="{esc(D['imageAlt'])}">
  <meta property="og:image:width" content="{D['imageWidth']}">
  <meta property="og:image:height" content="{D['imageHeight']}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(D['ogTitle'])}">
  <meta name="twitter:description" content="{esc(D['description'])}">
  <meta name="twitter:image" content="{SITE + D['image']}">
  <title>{esc(D['seoTitle'])}</title>
  <link rel="canonical" href="{URL}">
  <link rel="stylesheet" href="styles.css?v=20261014-inline-image-1">
  <link rel="stylesheet" href="navigation.css?v=20261021-search-1">
  <link rel="stylesheet" href="dossier-tables.css?v=20261119-ebook-1">
  <link rel="icon" type="image/svg+xml" href="assets/favicon.svg">
  <meta property="article:published_time" content="{D['datePublished']}">
  <meta property="article:modified_time" content="{D['dateModified']}">
  <meta property="article:section" content="{D['category']}">
  <meta name="author" content="{esc(D['schemaAuthor'])}">
  {''.join(f'<meta property="article:tag" content="{esc(tag)}">' for tag in tags)}
  <link rel="alternate" type="application/rss+xml" title="Uno Sguardo sull’Uomo" href="{SITE}feed.xml">
  <script type="application/ld+json" data-seo-schema>{json.dumps(schema, ensure_ascii=False, separators=(',', ':'))}</script>
</head>
<body><main class="newspaper">
  <div class="utility-bar"><span>Quotidiano indipendente di approfondimento</span><span>Politica, società e istituzioni</span><time class="current-date" datetime="{D['datePublished']}">{D['dateLabel']}</time></div>
  <header class="masthead"><a href="/" aria-label="Prima pagina"><img src="assets/testata.webp" width="1230" height="279" alt="Uno Sguardo sull'Uomo"></a></header>
  <nav class="nav" aria-label="Navigazione principale"><a href="/">Prima pagina</a><a href="indagini.html">Indagini</a><a href="ricerca-indagini.html">Ricerca indagini</a><a href="metodo.html">Metodo</a><a href="chi-siamo.html">Chi siamo</a><a href="contatti.html">Contatti</a></nav>
  <article class="article-page" data-macro-topic="{D['macroTopic']}" data-micro-topic="{D['category']}">
    <nav class="topic-breadcrumb" aria-label="Percorso tematico"><span class="topic-breadcrumb-macro">{D['macroTopic']}</span><span aria-hidden="true">›</span><a href="{D['categoryPath']}">{D['category']}</a><span aria-hidden="true">›</span><span aria-current="page">{esc(D['title'])}</span></nav>
    <header class="article-header"><a class="category-label" href="{D['categoryPath']}">{D['category']}</a><p class="eyebrow">DOSSIER</p><h1>{esc(D['title'])}</h1><p class="article-deck">{esc(D['deck'])}</p><div class="article-meta"><span>{esc(D['author'])}</span><time datetime="{D['datePublished']}">Pubblicato: {D['dateLabel']}</time><span>Tempo di lettura: {D['readingMinutes']} minuti</span></div><div class="topic-list" aria-label="Argomenti">{''.join(f'<span>{esc(tag)}</span>' for tag in tags)}</div></header>
    <figure class="article-hero"><img src="{D['image']}" width="{D['imageWidth']}" height="{D['imageHeight']}" alt="{esc(D['imageAlt'])}" fetchpriority="high"><figcaption>{esc(D['imageCaption'])}</figcaption></figure>
    <div class="article-layout"><div class="article-body">{body_html}
      <section class="sources" aria-labelledby="fonti"><h2 id="fonti">FONTI</h2><ul class="sources-list">{''.join(f'<li>{esc(source)}</li>' for source in sources)}</ul></section>
    </div></div>
  </article>
  <footer class="footer"><span>Uno Sguardo sull’Uomo — {D['category']}</span><span><a href="privacy-cookie.html">Privacy e Cookie Policy</a></span><span><a href="mailto:unosguardosulluomo@gmail.com">unosguardosulluomo@gmail.com</a></span></footer>
</main><script src="date.js?v=20260826-audit-1"></script></body></html>'''

(ROOT / D["slug"]).write_text(page, encoding="utf-8", newline="\n")


def card(kind: str = "archive-card", heading: str = "h3", eager: bool = False) -> str:
    priority = ' fetchpriority="high"' if eager else ' loading="lazy"'
    return (
        f'<article class="{kind}" data-dossier="{D["slug"]}">'
        f'<a class="story-image" href="{D["slug"]}" aria-label="Leggi il dossier {esc(D["title"])}">'
        f'<img src="{D["image"]}" width="{D["imageWidth"]}" height="{D["imageHeight"]}" alt="{esc(D["imageAlt"])}"{priority}></a>'
        f'<p class="eyebrow">{esc(D["cardEyebrow"])}</p><p class="archive-meta"><time datetime="{D["datePublished"]}">{D["dateLabel"]}</time></p>'
        f'<{heading}><a class="headline-link" href="{D["slug"]}">{esc(D["title"])}</a></{heading}><p>{esc(D["description"])}</p>'
        f'<a class="read-more" href="{D["slug"]}">Leggi il dossier →</a></article>'
    )


def dated_cards(markup: str) -> list[str]:
    cards = re.findall(r'<article class="archive-card".*?</article>', markup, re.S)
    return sorted(cards, key=lambda item: re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', item).group(1), reverse=True)


def change_card(markup: str, kind: str, heading: str) -> str:
    updated = re.sub(r'class="archive-card"', f'class="{kind}"', markup, count=1)
    updated = updated.replace('<h3>', f'<{heading}>', 1).replace('</h3>', f'</{heading}>', 1)
    return updated.replace(' fetchpriority="high"', ' loading="lazy"')


def current_date(markup: str) -> str:
    return re.sub(
        r'<time class="current-date" datetime="[^"]+">.*?</time>',
        f'<time class="current-date" datetime="{D["datePublished"]}">{D["dateLabel"]}</time>',
        markup,
        count=1,
    )


archive_path = ROOT / D["categoryPath"]
archive = archive_path.read_text(encoding="utf-8")
archive = re.sub(r'<article class="archive-card" data-dossier="' + re.escape(D["slug"]) + r'".*?</article>', '', archive, flags=re.S)
archive = archive.replace('<div class="archive-grid">', '<div class="archive-grid">\n' + card(), 1)
archive_path.write_text(current_date(archive), encoding="utf-8", newline="\n")

category_cards = dated_cards(archive_path.read_text(encoding="utf-8"))
indagini_path = ROOT / "indagini.html"
indagini = indagini_path.read_text(encoding="utf-8")
pattern = re.compile(r'(<section class="archive-section"><div class="archive-section-header"><h2><a class="headline-link" href="archivio-politica-italiana.html">Politica italiana</a></h2></div><div class="archive-grid">).*?(</div><a class="category-archive-link")', re.S)
indagini, count = pattern.subn(lambda match: match.group(1) + ''.join(category_cards[:3]) + match.group(2), indagini, count=1)
if count != 1:
    raise RuntimeError("Sezione Politica italiana non trovata in Indagini")
indagini_path.write_text(current_date(indagini), encoding="utf-8", newline="\n")

all_cards: list[str] = []
for name in ("archivio-politica-italiana.html", "archivio-politica-internazionale.html", "archivio-economia.html", "archivio-societa.html"):
    all_cards.extend(dated_cards((ROOT / name).read_text(encoding="utf-8")))
all_cards.sort(key=lambda item: re.search(r'datetime="(\d{4}-\d{2}-\d{2})"', item).group(1), reverse=True)
home_path = ROOT / "index.html"
home = home_path.read_text(encoding="utf-8")
lead_card = change_card(all_cards[0], "lead-story", "h1").replace(' loading="lazy"', ' fetchpriority="high"', 1)
side_cards = ''.join(change_card(item, "side-story", "h2") for item in all_cards[1:3])
latest_cards = ''.join(change_card(item, "story-card", "h3") for item in all_cards[3:6])
other_cards = ''.join(change_card(item, "story-card", "h3") for item in all_cards[6:9])
home = re.sub(r'<article class="lead-story".*?</article>', lead_card, home, count=1, flags=re.S)
home = re.sub(r'(<aside>).*?(</aside>)', lambda match: match.group(1) + side_cards + match.group(2), home, count=1, flags=re.S)
home = re.sub(r'(<section class="story-grid" aria-label="Ultime indagini">).*?(</section>)', lambda match: match.group(1) + latest_cards + match.group(2), home, count=1, flags=re.S)
home = re.sub(r'(<section class="story-grid" aria-label="Altre indagini recenti">).*?(</section>)', lambda match: match.group(1) + other_cards + match.group(2), home, count=1, flags=re.S)
home_path.write_text(current_date(home), encoding="utf-8", newline="\n")

pub_date = email.utils.format_datetime(datetime.fromisoformat(D["datePublished"]).replace(tzinfo=timezone.utc))
feed_path = ROOT / "feed.xml"
feed = feed_path.read_text(encoding="utf-8")
feed = re.sub(r'\s*<item>\s*<title>' + re.escape(esc(D["title"])) + r'</title>.*?</item>', '', feed, flags=re.S)
entry = f'    <item><title>{esc(D["title"])}</title><link>{URL}</link><guid isPermaLink="true">{URL}</guid><pubDate>{pub_date}</pubDate><category>{D["category"]}</category><description>{esc(D["description"])}</description></item>\n'
feed = feed.replace('    <atom:link href="https://unosguardosulluomo.github.io/feed.xml" rel="self" type="application/rss+xml"/>\n', '    <atom:link href="https://unosguardosulluomo.github.io/feed.xml" rel="self" type="application/rss+xml"/>\n' + entry, 1)
feed_path.write_text(feed, encoding="utf-8", newline="\n")

print(f"Creato {D['slug']} dal Word revisionato e aggiornati home, Indagini, archivio e feed")
