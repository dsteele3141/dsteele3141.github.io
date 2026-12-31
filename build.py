#!/usr/bin/env python3
"""Build the CV site into _site/.

Pages are content/*.html fragments wrapped in one template with the tab bar.
Markers in the fragments are filled in at build time:
  <!-- @metrics -->       h-index / citation line (Scholar by hand, OpenAlex live)
  <!-- @links -->         profile links from data/site.json
  <!-- @publications -->  the filterable list of journal articles (Zotero); never preprints or abstracts
  <!-- @preprints -->     preprints: data/publications.json 'preprints' plus any in Zotero
  <!-- @dtpreprints -->   only the hand-kept Dynamic Theory ones, for the stand-alone collaborators' page
  <!-- @pubcount -->      number of articles in the list
  <!-- @updated -->       build date

Zotero and OpenAlex are fetched live; if a fetch fails the last good copy in
data/cache/ is used, so the site always builds. Standard library only.
"""
import html, json, os, re, shutil, sys, urllib.request, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
CACHE = ROOT / "data" / "cache"
SITE = json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
PUBS = json.loads((ROOT / "data" / "publications.json").read_text(encoding="utf-8"))
TODAY = dt.date.today()
UA = {"User-Agent": "cv-site-builder/1.0 (static site build)"}


# ---------------------------------------------------------------- fetching
def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r), r.headers


def cached(name, fetch):
    """Run fetch(); on success refresh data/cache/<name>, else fall back to it."""
    path = CACHE / name
    try:
        data = fetch()
        CACHE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"fetched {name}")
        return data
    except Exception as e:  # network down, API change, rate limit ...
        print(f"WARNING: {name} fetch failed ({e}); using cache", file=sys.stderr)
        return json.loads(path.read_text(encoding="utf-8"))


def fetch_zotero():
    base = f"https://api.zotero.org/users/{SITE['zotero_user']}/publications/items?format=json&v=3&limit=100"
    items, start = [], 0
    while True:
        batch, hdr = get_json(f"{base}&start={start}")
        items += batch
        total = int(hdr.get("Total-Results", len(items)))
        if not batch or len(items) >= total:
            return items
        start += 100


def fetch_openalex_author():
    a, _ = get_json(f"https://api.openalex.org/authors/{SITE['openalex_author']}")
    return {k: a.get(k) for k in ("works_count", "cited_by_count", "summary_stats")}


def fetch_openalex_works():
    works, cursor = [], "*"
    while cursor:
        url = (f"https://api.openalex.org/works?filter=author.id:{SITE['openalex_author']}"
               f"&per_page=200&cursor={cursor}&select=doi,title,publication_year,cited_by_count,type")
        d, _ = get_json(url)
        works += d["results"]
        cursor = d["meta"].get("next_cursor")
        if not d["results"]:
            break
    return works


# ---------------------------------------------------------------- publications
def esc(s):
    return html.escape(s or "", quote=True)


def year_of(item):
    for s in ((item.get("meta") or {}).get("parsedDate", ""), item["data"].get("date", "")):
        m = re.search(r"\b(19|20)\d{2}\b", str(s))
        if m:
            return int(m.group(0))
    return 0


def is_me(c):
    ln = c.get("lastName") or (c.get("name", "").split() or [""])[-1]
    fn = (c.get("firstName") or (c.get("name", "").split() or [""])[0]).lower().strip()
    return ln.lower() == "steele" and (fn[:1] in ("j", "d") or "douglas" in fn)


def author_html(creators):
    people = [c for c in creators if c.get("creatorType", "author") == "author"]
    def name(c):
        if c.get("lastName"):
            ini = "".join(p[0] + "." for p in re.split(r"[\s.\-]+", c.get("firstName") or "") if p)
            n = f"{c['lastName']} {ini}".strip()
        else:
            n = c.get("name", "")
        return f"<b>{esc(n)}</b>" if is_me(c) else esc(n)
    if len(people) <= 8:
        return ", ".join(name(c) for c in people)
    shown = people[:6]
    me = [c for c in people[6:-1] if is_me(c)]
    parts = [name(c) for c in shown] + ["…"]
    if me:
        parts += [name(me[0]), "…"]
    parts.append(name(people[-1]))
    return ", ".join(parts)


def norm_doi(d):
    d = (d or "").lower().strip()
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", d)


def kind_of(d):
    j = (d.get("publicationTitle") or "").lower()
    t = d.get("title") or ""
    if d.get("itemType") == "preprint" or re.search(r"rxiv|research square|preprints\.org", j):
        return "preprint"
    if re.match(r"^[PS]\.\d", t):
        return "abstract"
    return "article"


def topics_of(key, d):
    if key in PUBS["overrides"]:
        return PUBS["overrides"][key]
    text = f"{d.get('title', '')} {d.get('publicationTitle', '')}"
    found = [t["id"] for t in PUBS["topics"] if re.search(t["re"], text, re.I)]
    return found or ["other"]


def entry_bits(d, cites):
    """Authors, title, venue, DOI and citations of one Zotero item, as HTML pieces."""
    doi = norm_doi(d.get("DOI"))
    bits = [f'<span class="au">{author_html(d.get("creators", []))}</span>',
            f'<span class="ti">{esc(d["title"].rstrip("."))}.</span>']
    venue = esc(d.get("publicationTitle") or d.get("repository"))
    vol = esc(d.get("volume"))
    if venue:
        v = f"<i>{venue}</i>"
        if vol and "press" not in vol.lower():
            v += f" {vol}" + (f"({esc(d.get('issue'))})" if d.get("issue") else "") + (f": {esc(d.get('pages'))}" if d.get("pages") else "")
        bits.append(v + ".")
    if doi:
        bits.append(f'<a class="doi" href="https://doi.org/{esc(doi)}">doi:{esc(doi)}</a>')
        if cites.get(doi):
            bits.append(f'<span class="cites" title="Citations (OpenAlex)">cited {cites[doi]}</span>')
    return bits


def build_preprints(zitems, cites):
    """Grouped by year, newest year first: hand-kept preprints in file (reading) order, then Zotero's, newest first."""
    def base(doi):  # ignore the version, so a new version isn't listed twice
        return re.sub(r"\.?v\d+$", "", norm_doi(doi))
    hand = [(p["date"], {**p, "publicationTitle": p["server"], "creators": [
        {"firstName": "Douglas", "lastName": "Steele"}]}) for p in PUBS["preprints"]]
    seen = {base(d["DOI"]) for _, d in hand}
    published = {base(k): v for k, v in PUBS["preprints_published"].items()}
    zot = [(date or str(y), d) for y, date, _, d in zitems if not (d.get("DOI") and base(d["DOI"]) in seen)]
    rows, last = [], None
    for date, d in sorted(hand + sorted(zot, key=lambda x: x[0], reverse=True), key=lambda x: x[0][:4], reverse=True):
        if date[:4] != last:
            rows.append(("</ol>" if last else "") + f'<h3 class="yr">{date[:4]}</h3>' + (f"<p>{intro}</p>" if (intro := PUBS.get("preprints_intro", {}).get(date[:4])) else "") + '<ol class="pubs">')
            last = date[:4]
        bits = entry_bits(d, cites)
        pub = published.get(base(d["DOI"])) if d.get("DOI") else None
        mark = "*" if pub else ""  # key at the top of the page
        bits[1] = bits[1].replace("</span>", mark + "</span>")
        if d.get("link"):  # DOI not registered yet: show it, but open the server's page
            bits = [b.replace(f'https://doi.org/{esc(norm_doi(d["DOI"]))}', esc(d["link"])) for b in bits]
        if not d.get("DOI") and re.match(r"https?://", d.get("url") or ""):  # no DOI: link the Zotero URL
            bits.append(f'<a class="doi" href="{esc(d["url"])}">{esc(d["url"].split("/")[2])}</a>')
        if pub:
            bits.append(f'Now published in <i>{esc(pub["journal"])}</i>. <a class="doi" href="https://doi.org/{esc(pub["DOI"])}">doi:{esc(pub["DOI"])}</a>')
        if d.get("explainer"):
            bits.append(f'<br><a href="{esc(d["explainer"])}">Explainer</a>')
        rows.append(f'<li>{" ".join(bits)}</li>')
    return "\n".join(rows + ["</ol>"])


def build_dtpreprints(cites):
    """The hand-kept Dynamic Theory preprints, in file (reading) order, each with its Explainer link."""
    rows = ['<ol class="pubs">']
    for p in PUBS["preprints"]:
        bits = entry_bits({**p, "publicationTitle": p["server"], "creators": [
            {"firstName": "Douglas", "lastName": "Steele"}]}, cites)
        if p.get("link"):  # DOI not registered yet: show it, but open the server's page
            bits = [b.replace(f'https://doi.org/{esc(norm_doi(p["DOI"]))}', esc(p["link"])) for b in bits]
        if p.get("explainer"):
            bits.append(f'<br><a href="{esc(p["explainer"])}">Explainer</a>')
        rows.append(f'<li>{" ".join(bits)}</li>')
    return "\n".join(rows + ["</ol>"])


def build_publications(zitems, cites):
    items = []
    for it in zitems:
        d = it["data"]
        if (it["key"] in PUBS["exclude_keys"] or d["itemType"] in ("attachment", "note", "bookSection")
                or not (d.get("title") or "").strip() or not any(is_me(c) for c in d.get("creators", []))):
            continue  # book chapters come from the hand-kept list instead
        y = year_of(it)
        if not y:
            continue
        items.append((y, (it.get("meta") or {}).get("parsedDate", ""), it["key"], d))
    items.sort(key=lambda x: (x[0], x[1]), reverse=True)
    dois = {norm_doi(d.get("DOI")) for *_, d in items} | {norm_doi(p["DOI"]) for p in PUBS["preprints"]}
    preprints = [x for x in items if kind_of(x[3]) == "preprint"]
    items = [x for x in items if kind_of(x[3]) == "article"]  # conference abstracts are not listed anywhere

    labels = {t["id"]: t["label"] for t in PUBS["topics"]}
    labels["other"] = PUBS["other_label"]
    counts = {k: 0 for k in labels}
    rows, last_year = [], None
    for y, _, key, d in items:
        tops = topics_of(key, d)
        for t in tops:
            counts[t] = counts.get(t, 0) + 1
        if y != last_year:
            if last_year is not None:
                rows.append("</ol>")
            rows.append(f'<h3 class="yr" data-year="{y}">{y}</h3><ol class="pubs">')
            last_year = y
        chips = "".join(f'<span class="tp tp-{t}">{esc(labels[t])}</span>' for t in tops)
        rows.append(f'<li data-t="{" ".join(tops)}" >{" ".join(entry_bits(d, cites))}<span class="tps">{chips}</span></li>')
    rows.append("</ol>")

    order = [t["id"] for t in PUBS["topics"]] + ["other"]
    chips = ['<button class="chip on" data-t="all">All <span>{}</span></button>'.format(len(items))]
    chips += [f'<button class="chip" data-t="{t}">{esc(labels[t])} <span>{counts[t]}</span></button>'
              for t in order if counts.get(t)]
    controls = (f'<div class="filters" role="group" aria-label="Filter by topic">{"".join(chips)}</div>'
                '<div class="filters2"><input type="search" id="q" placeholder="Search titles, authors, journals" aria-label="Search publications">'
                '<span id="n" aria-live="polite"></span></div>')
    return controls + '<div id="publist">' + "\n".join(rows) + "</div>", len(items), dois, build_preprints(preprints, cites)


# ---------------------------------------------------------------- page assembly
def metrics_html(oa):
    s = SITE["scholar"]
    checked = dt.date.fromisoformat(s["checked_on"])
    h = (oa.get("summary_stats") or {}).get("h_index")
    return (f'<p class="metrics"><a href="{esc(s["url"])}">Google Scholar</a> h-index <b>{s["h_index"]}</b> '
            f'<span class="mut">(checked {checked:%b %Y})</span> · '
            f'<a href="https://openalex.org/authors/{SITE["openalex_author"]}">OpenAlex</a> h-index <b>{h}</b>, '
            f'{oa.get("cited_by_count", 0):,} citations, {oa.get("works_count")} works '
            f'<span class="mut">(updated {TODAY:%d %b %Y})</span></p>')


def links_html():
    return '<p class="links">' + " · ".join(f'<a href="{esc(l["url"])}">{esc(l["label"])}</a>' for l in SITE["links"]) + "</p>"


def standalone(tab, body):
    """A page for collaborators: nothing on it leads to the CV (no menu, profile links, photo or credentials)."""
    url = SITE["base_url"] + tab["file"]
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(tab["title"])}</title>
<meta name="description" content="{esc(tab["description"])}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(tab["title"])}"><meta property="og:type" content="website">
<meta property="og:description" content="{esc(tab["description"])}"><meta property="og:url" content="{url}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Libre+Caslon+Text:ital@0;1&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<main id="main">
{body}
</main>
</body>
</html>
"""


def page(tab, body):
    if tab.get("standalone"):
        return standalone(tab, body)
    nav = "".join(
        f'<a href="{t["file"] if t["file"] != "index.html" else "./"}"{" class=here aria-current=page" if t is tab else " class=here" if t["file"] == tab.get("parent") else ""}>'
        f'<b>{esc(t["label"])}</b><span>{esc(t["blurb"])}</span></a>' for t in SITE["tabs"])
    title = SITE["name"] if tab["file"] == "index.html" else f'{tab["title"]} · {SITE["name"]}'
    url = SITE["base_url"] + ("" if tab["file"] == "index.html" else tab["file"])
    ld = ""
    if tab["file"] == "index.html":
        ld = '<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org", "@type": "Person", "name": "Douglas Steele",
            "honorificPrefix": "Prof", "honorificSuffix": "MD PhD FRCPsych",
            "jobTitle": "Clinical Professor and Professor of Neuroimaging; Consultant Psychiatrist",
            "affiliation": {"@type": "CollegeOrUniversity", "name": "University of Dundee"},
            "image": SITE["base_url"] + "assets/DS.jpg", "url": SITE["base_url"],
            "sameAs": [l["url"] for l in SITE["links"]]}) + "</script>"
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(SITE['description'])}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}"><meta property="og:type" content="profile">
<meta property="og:url" content="{url}"><meta property="og:image" content="{SITE['base_url']}assets/DS.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Libre+Caslon+Text:ital@0;1&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css">
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header><a class="brand" href="./">{esc(SITE['name'])} <span>{esc(SITE['credentials'])}</span></a></header>
<nav class="tabs" aria-label="Sections">{nav}</nav>
<main id="main"{' class="wide"' if tab['file'] == 'publications.html' else ''}>
{body}
</main>
<footer><main>{links_html()}<p>Last built {TODAY:%d %B %Y}. Publications from <a href="https://www.zotero.org/dsteele333">Zotero</a>; citation counts from <a href="https://openalex.org/">OpenAlex</a>.</p></main></footer>
{'<script src="assets/pubs.js"></script>' if tab['file'] == 'publications.html' else ''}
</body>
</html>
"""


def main():
    zitems = cached("zotero.json", fetch_zotero)
    oa = cached("openalex_author.json", fetch_openalex_author)
    works = cached("openalex_works.json", fetch_openalex_works)
    cites = {norm_doi(w.get("doi")): w.get("cited_by_count", 0) for w in works if w.get("doi")}

    pubs_html, npubs, zdois, pre_html = build_publications(zitems, cites)
    fills = {
        "metrics": metrics_html(oa),
        "links": links_html(),
        "publications": pubs_html,
        "preprints": pre_html,
        "dtpreprints": build_dtpreprints(cites),
        "pubcount": str(npubs),
        "updated": f"{TODAY:%d %B %Y}",
        "reports": "<ol class='plain refs'>" + "".join(f"<li>{r}</li>" for r in PUBS["reports"]) + "</ol>",
        "cpd": "<ol class='plain refs'>" + "".join(f"<li>{r}</li>" for r in PUBS["cpd"]) + "</ol>",
        "chapters": "<ol class='plain refs'>" + "".join(f"<li>{r}</li>" for r in PUBS["chapters"]) + "</ol>",
    }

    OUT.mkdir(exist_ok=True)  # empty it rather than delete it: a preview server may have it open
    for p in OUT.iterdir():
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    pages = SITE["tabs"] + SITE["subpages"]
    for tab in pages:
        body = (ROOT / "content" / tab["content"]).read_text(encoding="utf-8")
        body = re.sub(r"<!-- @(\w+) -->", lambda m: fills.get(m.group(1), m.group(0)), body)
        left = re.findall(r"<!-- @\w+ -->", body)
        if left:
            sys.exit(f"{tab['content']}: unknown markers {left}")
        (OUT / tab["file"]).write_text(page(tab, body), encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE['base_url']}sitemap.xml\n")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE['base_url']}{'' if t['file'] == 'index.html' else t['file']}</loc>"
                  f"<lastmod>{TODAY}</lastmod></url>\n" for t in pages) + "</urlset>\n")

    # Papers OpenAlex knows about that are not in Zotero 'My Publications': a to-do list, not published.
    missing = sorted((w for w in works if w.get("doi") and norm_doi(w["doi"]) not in zdois
                      and w.get("type") not in ("paratext", "erratum", "dataset")),
                     key=lambda w: -(w.get("publication_year") or 0))
    report = ["# In OpenAlex but not in Zotero 'My Publications'", "",
              "Check each one is yours before adding it to Zotero. Built " + str(TODAY), ""]
    report += [f"- {w.get('publication_year')} {w.get('title')} - https://doi.org/{norm_doi(w['doi'])}" for w in missing]
    (ROOT / "missing_from_zotero.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    stale = (TODAY - dt.date.fromisoformat(SITE["scholar"]["checked_on"])).days > 183
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"scholar_stale={'true' if stale else 'false'}\n")
    print(f"built {len(pages)} pages, {npubs} publications, {len(missing)} OpenAlex works not in Zotero"
          + ("; Google Scholar h-index is over 6 months old" if stale else ""))


if __name__ == "__main__":
    main()
