#!/usr/bin/env python3
"""Rebuild README.md, the web pages, llms.txt and conferences-2027.ics from the CSV files.

Usage: python3 build.py                      rebuild, keeping the "Checked" date
       python3 build.py "25 December 2026"   rebuild after checking every community on that date

Each community's status is worked out from last_activity and the "Checked" date,
then saved in communities.csv, so there is no need to edit it by hand.
"""
import csv, html, os, re, sys
from datetime import date, datetime, timedelta

CHECKED = sys.argv[1] if len(sys.argv) > 1 else re.search(r"^Checked (.+)\.$", open("README.md", encoding="utf-8").read(), re.M).group(1)
read = lambda f: list(csv.DictReader(open(f, encoding="utf-8")))
comms, officers, confs = read("communities.csv"), read("officers.csv"), read("conferences.csv")
E = html.escape
MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
STATUS = ["Active", "Quiet", "Unconfirmed", "Dormant"]
ids = [c["id"] for c in comms]
assert len(ids) == len(set(ids)) and all(o["community_id"] in ids for o in officers)

def months_before(d, k):
    y, m = divmod(d.year * 12 + d.month - 1 - k, 12)
    return date(y, m + 1, min(d.day, 28))

def status(last, checked):
    """Active: event in the last 4 months. Quiet: 4 to 12 months ago. Dormant: over 2 years ago. Otherwise Unconfirmed."""
    if not last: return "Unconfirmed"
    d = date.fromisoformat(last if len(last) == 10 else last + "-28")
    return ("Active" if d >= months_before(checked, 4) else "Quiet" if d >= months_before(checked, 12)
            else "Unconfirmed" if d >= months_before(checked, 24) else "Dormant")

for c in comms: c["status"] = status(c["last_activity"], datetime.strptime(CHECKED, "%d %B %Y").date())
with open("communities.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, list(comms[0]), lineterminator='\r\n')
    w.writeheader(); w.writerows(comms)
comms.sort(key=lambda c: STATUS.index(c["status"]))
team = {i: [o for o in officers if o["community_id"] == i] for i in ids}

def day(s):
    p = s.split("-")
    return (f"{MON[int(p[1])-1]} {int(p[2])}, {p[0]}" if len(p) == 3 else f"{MON[int(p[1])-1]} {p[0]}") if s else ""

def when(r):
    if not r["start"]: return r["when"]
    a, b = date.fromisoformat(r["start"]), date.fromisoformat(r["end"])
    s = f"{MON[a.month-1]} {a.day}" + ("" if a == b else f"-{b.day}" if a.month == b.month else f" - {MON[b.month-1]} {b.day}")
    return f"{s}, {a.year}" + (f" ({r['when']})" if r["when"] else "")

def activity(c, link):
    out = []
    if c["last_activity"]: out.append(f'{day(c["last_activity"])}: ' + link(c["last_event"], c["last_event_url"]))
    else: out.append("No dated event found")
    return out

companies, services = read("companies.csv"), read("service-providers.csv")
for f in (companies, services):
    assert len({c["name"].lower() for c in f}) == len(f) and all(c["city"] and c["category"] and c["website"] and c["hq_source"] for c in f)

founders = read("service-provider-founders.csv")
assert all(p["company"] in {c["name"] for c in services} and p["name"] and p["title"] and p["source"] for p in founders)
founded = lambda c: [p for p in founders if p["company"] == c["name"]]

# README
ml = lambda t, u: f"[{t}]({u})" if u else t
mark = lambda o: "†" if o["linkedin_found_by"] == "search match" else ""
def person_md(o): return f'{ml(o["name"], o["linkedin"])}{mark(o)}, {o["title"]}'
def person_ht(o): return (f'<a href="{E(o["linkedin"])}">{E(o["name"])}</a>{mark(o)}' if o["linkedin"] else E(o["name"])) + f', {E(o["title"])}'
def links_md(c):
    """Website, LinkedIn and events links in one cell, each on its own line."""
    ls = [("Website", c["website"]), ("LinkedIn", c["linkedin"]), (c["events_label"], c["events_url"])]
    return "<br>".join(ml(t.replace(" ", "&nbsp;"), u) for t, u in ls if u) or "-"
def about_md(c):
    """Description, schedule and who can join, folded away so the table stays compact."""
    return (f'<details><summary>About</summary>{E(c["description"])}<br><b>Meets:</b> {E(c["meets"])}'
            f'<br><b>Who:</b> {E(c["who_can_join"])}</details>')
def activity_md(c):
    """Month of the last known event, with the event and the notes folded away."""
    a = lambda t, u: f'<a href="{E(u)}">{E(t)}</a>' if u else E(t)
    parts = activity(c, a) if c["last_activity"] else []
    if c["notes"]: parts.append(f'<b>Notes:</b> {E(c["notes"])}')
    top = f'Last event: {day(c["last_activity"][:7])}' if c["last_activity"] else "No dated event found"
    return top + (f'<details><summary>Details</summary>{"<br>".join(parts)}</details>' if parts else "")
def people_md(c):
    t = team[c["id"]]
    if not t: return "None published"
    s = "<br>".join(map(person_md, t[:3]))
    if len(t) > 3: s += f"<details><summary>{len(t)-3} more</summary>" + "<br>".join(map(person_ht, t[3:])) + "</details>"
    return s
md = ""
for s in STATUS:
    rs = [c for c in comms if c["status"] == s]
    if not rs: continue
    md += f"### {s} ({len(rs)})\n\n| Community | Links | Officers | Activity and notes |\n|---|---|---|---|\n"
    for c in rs:
        md += "| " + " | ".join([f'**{c["name"]}**<br>{c["region"]}{about_md(c)}', links_md(c),
            people_md(c), activity_md(c)]) + " |\n"
    md += "\n"
cmd = "| Conference | Dates | City | CFP | About |\n|---|---|---|---|---|\n"
for r in confs:
    cmd += f'| [**{r["name"]}**]({r["url"]}) | {when(r)} | {r["city"]} | {ml(r["cfp"], r["cfp_url"]) or "-"} | {r["about"]} |\n'

def person_md_f(p): return f'{ml(p["name"], p["linkedin"])}, {p["title"]}'
def co_md(f, people=False):
    out = ""
    for k in sorted({c["category"] for c in f}):
        rs = [c for c in f if c["category"] == k]
        out += f"**{k} ({len(rs)})**\n\n| Company | City | LinkedIn |{" Founders |" if people else ""}\n|---|---|---|{"---|" if people else ""}\n"
        out += "".join(f'| [{c["name"]}]({c["website"]}) | [{c["city"]}]({c["hq_source"]}) | {ml("LinkedIn", c["linkedin"]) if c["linkedin"] else "-"} |{" " + ("<br>".join(person_md_f(p) for p in founded(c)) or "-") + " |" if people else ""}\n' for c in rs) + "\n"
    return out.rstrip()

# Web page
hl = lambda t, u: f'<a href="{E(u)}">{E(t)}</a>' if u else E(t)
def people_page(c):
    t = team[c["id"]]
    if not t: return '<span class="none">None published</span>'
    li = lambda x: "<ul>" + "".join(f"<li>{person_ht(o)}</li>" for o in x) + "</ul>"
    s = li(t[:3])
    if len(t) > 3: s += f'<details><summary>{len(t)-3} more</summary>{li(t[3:])}</details>'
    return s
rows = ""
for c in comms:
    find = " ".join([c[k] for k in ("name", "type", "region", "description", "notes", "who_can_join")] + [o["name"] for o in team[c["id"]]]).lower()
    act = activity(c, hl)
    cell = lambda label, body, k="": f'<td data-l="{label}"{f" class={k}" if k else ""}>{body}</td>'
    none = '<span class="none">None found</span>'
    rows += (f'<tr id="{c["id"]}" data-s="{c["status"]}" data-t="{E(c["type"])}" data-q="{E(find)}">'
        f'<th scope="row"><span class="nm">{E(c["name"])}</span><span class="rg">{E(c["region"])}</span></th>'
        + cell("Status", f'<span class="st {c["status"].lower()}">{c["status"]}</span><p>{act[0]}</p>' + (f"<p>{act[1]}</p>" if len(act) > 1 else ""))
        + cell("Description", f'{E(c["description"])}<p class="mt">{E(c["meets"])}.</p><p class="mt">{E(c["who_can_join"])}.</p>')
        + cell("Website", hl("Website", c["website"]), "ln") + cell("LinkedIn", hl("LinkedIn", c["linkedin"]) if c["linkedin"] else none, "ln")
        + cell("Events", hl(c["events_label"], c["events_url"]) if c["events_url"] else none, "ln")
        + cell("Officers", people_page(c)) + cell("Notes", E(c["notes"])) + "</tr>\n")
def co_rows(f, people=False):
    out = ""
    for c in f:
        q = " ".join([c[k] for k in ("name", "city", "category", "notes")] + [p["name"] for p in founded(c) if people]).lower()
        cell = lambda label, body, k="": f'<td data-l="{label}"{f" class={k}" if k else ""}>{body}</td>'
        out += (f'<tr data-s="{E(c["city"])}" data-t="{E(c["category"])}" data-q="{E(q)}"><th scope="row"><span class="nm">{E(c["name"])}</span>'
            + (f'<span class="rg">{E(c["notes"])}</span>' if c["notes"] else "") + "</th>" + cell("City", E(c["city"])) + cell("Category", E(c["category"]))
            + cell("Website", hl("Website", c["website"]), "ln") + cell("LinkedIn", hl("LinkedIn", c["linkedin"]) if c["linkedin"] else '<span class="none">None found</span>', "ln")
            + (cell("Founders", "<ul>" + "".join(f'<li>{hl(p["name"], p["linkedin"])}, {E(p["title"])}</li>' for p in founded(c)) + "</ul>" if founded(c) else '<span class="none">Not listed</span>') if people else "")
            + cell("Source", hl(c["hq_basis"], c["hq_source"])) + "</tr>\n")
    return out.rstrip()
co_opts = lambda f, k: "".join(f"<option>{E(x)}</option>" for x in sorted({c[k] for c in f}))
crow = "".join(f'<li><span class="d">{when(r)}</span><div><a class="tn" href="{E(r["url"])}">{E(r["name"])}</a><p>{E(", ".join(x for x in (r["city"], r["venue"]) if x))}</p><p>{E(r["about"])}</p>'
    + (f'<p class="cfp">CFP: {hl(r["cfp"], r["cfp_url"])}</p>' if r["cfp"] else "") + "</div></li>\n" for r in confs)
opts = "".join(f'<option>{E(t)}</option>' for t in sorted({c["type"] for c in comms}))
n = {s: sum(c["status"] == s for c in comms) for s in STATUS}
sub = {"MD_COMMUNITIES": md.rstrip(), "MD_CONFERENCES": cmd.rstrip(), "ROWS": rows.rstrip(), "CONFERENCES": crow.rstrip(), "TYPES": opts, "CHECKED": CHECKED,
       "COUNT": len(comms), "ACTIVE": n["Active"], "QUIET": n["Quiet"], "UNCONFIRMED": n["Unconfirmed"], "DORMANT": n["Dormant"], "CONFS": len(confs),
       "COMPANIES": len(companies), "SERVICES": len(services), "MD_COMPANIES": co_md(companies), "MD_SERVICES": co_md(services, True),
       "CO_ROWS": co_rows(companies), "CO_TYPES": co_opts(companies, "category"), "CO_CITIES": co_opts(companies, "city"),
       "SV_ROWS": co_rows(services, True), "SV_TYPES": co_opts(services, "category"), "SV_CITIES": co_opts(services, "city")}
for src, out in (("templates/README.md", "README.md"), ("templates/home.html", "index.html"),
                 ("templates/communities.html", "communities/index.html"), ("templates/conferences.html", "conferences/index.html"),
                 ("templates/companies.html", "companies/index.html"), ("templates/service-providers.html", "service-providers/index.html")):
    s = open(src, encoding="utf-8").read()
    for k, v in sub.items(): s = s.replace("{{" + k + "}}", str(v))
    assert "{{" not in s, "unfilled placeholder in " + src
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    open(out, "w", encoding="utf-8").write(s)

# Calendar
esc = lambda s: s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")
def fold(l):
    out = l[:74]; l = l[74:]
    while l: out += "\r\n " + l[:73]; l = l[73:]
    return out
ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//anshug//washington-dc-cyber-map//EN", "CALSCALE:GREGORIAN", "X-WR-CALNAME:Washington DC Security Conferences 2027"]
for r in confs:
    if not r["start"]: continue
    slug = re.sub(r"[^a-z0-9]+", "-", r["name"].lower()).strip("-")
    ics += ["BEGIN:VEVENT", f"UID:{slug}-2027@washington-dc-cyber-map", f"DTSTAMP:{date.today():%Y%m%d}T000000Z",
            f'DTSTART;VALUE=DATE:{date.fromisoformat(r["start"]):%Y%m%d}', f'DTEND;VALUE=DATE:{date.fromisoformat(r["end"])+timedelta(1):%Y%m%d}',
            "SUMMARY:" + esc(r["name"] + (f' ({r["when"]})' if r["when"] else "")), "LOCATION:" + esc(", ".join(x for x in (r["venue"], r["city"]) if x)), "URL:" + r["url"], "TRANSP:TRANSPARENT", "END:VEVENT"]
ics.append("END:VCALENDAR")
open("conferences-2027.ics", "w", encoding="utf-8", newline="").write("\r\n".join(map(fold, ics)) + "\r\n")
# Sitemap for search engines
SITE = "https://anshug.github.io/washington-dc-cyber-map/"
day_checked = datetime.strptime(CHECKED, "%d %B %Y").date().isoformat()
open("sitemap.xml", "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{day_checked}</lastmod></url>\n" for p in ("", "communities/", "conferences/", "companies/", "service-providers/")) + "</urlset>\n")
# llms.txt: a plain summary of the site for AI assistants
CITY = "Washington DC"
item = lambda name, url, *more: f"- [{name}]({url})" + (": " + ", ".join(x for x in more if x) if any(more) else "")
open("llms.txt", "w", encoding="utf-8").write(f"""# {CITY} Cyber Map

> A free, open directory of the {CITY} cybersecurity ecosystem by Anshu Gupta: {len(comms)} security communities with organizers and activity status, {len(confs)} security conferences, {len(companies)} cybersecurity product companies and {len(services)} service providers. Communities last checked {CHECKED}. Licensed under CC BY 4.0, attribution to Anshu Gupta required.

## Pages

- [Home]({SITE}): Overview of the map.
- [Communities]({SITE}communities/): Security communities, their organizers, links and most recent event found.
- [Conferences]({SITE}conferences/): Security conferences in 2027. [Calendar file]({SITE}conferences-2027.ics)
- [Companies]({SITE}companies/): Cybersecurity product companies headquartered in the area.
- [Service Providers]({SITE}service-providers/): Security service providers headquartered in the area.

## Data

- [communities.csv]({SITE}communities.csv), [officers.csv]({SITE}officers.csv), [conferences.csv]({SITE}conferences.csv), [companies.csv]({SITE}companies.csv), [service-providers.csv]({SITE}service-providers.csv), [service-provider-founders.csv]({SITE}service-provider-founders.csv)
- [Source on GitHub](https://github.com/anshug/washington-dc-cyber-map)

## Communities

""" + "\n".join(item(c["name"], c["website"] or c["last_event_url"], "status " + c["status"]) if c["website"] or c["last_event_url"] else f'- {c["name"]}: status {c["status"]}' for c in comms) + """

## Conferences

""" + "\n".join(item(r["name"], r["url"], when(r), r["city"]) for r in confs) + """

## Companies

""" + "\n".join(item(c["name"], c["website"], c["category"], c["city"]) for c in companies) + """

## Service Providers

""" + "\n".join(item(c["name"], c["website"], c["category"], c["city"], "founded by " + " and ".join(p["name"] for p in founded(c)) if founded(c) else "") for c in services) + """

## Related

- [Bay Area Cyber Map](https://anshug.github.io/bay-area-cyber-map/)\n- [New York City Cyber Map](https://anshug.github.io/nyc-cyber-map/)\n- [Boston Cyber Map](https://anshug.github.io/boston-cyber-map/)\n- [Anshu Gupta](https://www.anshugupta.com/)
""")
print(len(comms), "communities,", len(officers), "officer entries,", len(confs), "conferences,", len(companies), "companies,", len(services), "service providers;", n)
