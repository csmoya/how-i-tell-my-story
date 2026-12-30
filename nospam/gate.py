"""The gate decides answer or stay quiet before anything is drafted, and the log keeps the quiet ones too."""
import datetime, json, os, sys

TYPES = ("answers", "extends", "nuances", "refutes", "nothing")
# M measured (number, base, date) · E empirical (a practice you use) · D a distinction only · F a public source · N nothing
EVIDENCE = tuple("MEDFN")


def days(date, today):
    return (today - datetime.date.fromisoformat(date)).days


def clean_url(url):
    u = url.strip().split("?")[0].split("#")[0].rstrip("/").lower()
    if not u.startswith("https://"):
        raise ValueError("needs the full address, with https://")
    return u


def is_reply(url):
    """Answering someone who answered you. Marked in the address: …/reply-name."""
    return "/reply-" in url


def site_brakes(site, threads, now, cfg, url=""):
    lim = cfg["limits"]
    mine = [x for x in threads if x["site"] == site and x.get("posted_on")]
    no = []
    if any(x.get("moderated") for x in mine):
        no.append("that site already warned or deleted: stopped until you reopen it")
    if is_reply(url):
        return no
    # Limits are for what you start; replying neither spends nor waits.
    threads = [x for x in threads if not is_reply(x.get("url", ""))]
    mine = [x for x in mine if not is_reply(x.get("url", ""))]
    window = datetime.timedelta(hours=lim["burst_hours"])
    recent = sorted(t for t in (datetime.datetime.fromisoformat(x["posted_at"]) for x in mine if x.get("posted_at"))
                    if now - t < window)
    if sum(x["posted_on"] == now.date().isoformat() for x in mine) >= lim["per_day"]:
        no.append(f"already {lim['per_day']} posts today on that site: free tomorrow")
    elif len(recent) >= lim["per_burst"]:
        free = recent[-lim["per_burst"]] + window
        no.append(f"already {lim['per_burst']} posts in {lim['burst_hours']} hours on that site: free at {free:%H:%M}")
    for fam in cfg["families"]:
        if no or not site.startswith(fam["prefix"]):
            continue
        last = {}  # latest post in each of the other sites of the family inside the window
        for x in threads:
            if x.get("posted_at") and x["site"].startswith(fam["prefix"]) and x["site"] != site:
                t = datetime.datetime.fromisoformat(x["posted_at"])
                if now - t < window:
                    last[x["site"]] = max(t, last.get(x["site"], t))
        n = fam["max_sites_per_burst"]
        if len(last) >= n:
            free = sorted(last.values())[-n] + window
            no.append(f"already {n} sites under {fam['prefix']} in {lim['burst_hours']} hours: free at {free:%H:%M}")
    return no


def verdict(t, threads, now, cfg):
    """Reasons to stay quiet; an empty list means you may draft."""
    no, kind, ev, date = [], t["type"], t["evidence"], t["evidence_date"]
    if kind == "nothing" or ev == "N":
        no.append("nothing of your own to add")
    if ev == "D" and kind != "nuances":
        no.append("reasoning without a practice can only nuance, as a hypothesis")
    if ev == "F" and kind != "refutes":
        no.append("a public source alone can only refute")
    if kind == "refutes" and ev not in "MF":
        no.append("refuting needs a measurement or a public source")
    if ev in "MEF":
        if not date:
            no.append("the evidence has no date")
        elif days(date, now.date()) > cfg["evidence_max_age_days"]:
            no.append(f"the evidence is over {cfg['evidence_max_age_days']} days old: check it again and date it today")
    if 0 in (t["novelty"], t["usefulness"]):
        no.append("already said, or it only shows you off")
    elif 2 not in (t["novelty"], t["usefulness"]):
        no.append("neither quite new nor an answer to the question")
    return no + site_brakes(t["site"], threads, now, cfg, t["url"])


def pending(threads, today, cfg):
    return [x for x in threads if x.get("posted_on") and not x.get("reviewed_on")
            and days(x["posted_on"], today) >= cfg["review_after_days"]]


def read(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except ValueError:
        sys.exit(f"{path} is broken: fix it by hand, do not delete it.")


def write(threads, path):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(threads, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def summary(threads, cfg):
    pub = [x for x in threads if x.get("posted_on")]
    rev = [x for x in pub if x.get("reviewed_on")]
    useful = sum(x["replies"] > 0 for x in rev)
    lines = [f"evaluated {len(threads)} · quiet {sum(x['verdict'] == 'quiet' for x in threads)} · posted {len(pub)} · "
             f"edited {sum(bool(x.get('edited')) for x in pub)} · reviewed {len(rev)} · with a reply {useful} · "
             f"moderated {sum(bool(x.get('moderated') or x.get('reopened_on')) for x in pub)}"]
    stop = cfg["stop_rule"]
    if len(rev) >= stop["after_reviewed"] and useful < stop["min_with_reply"]:
        lines.append(f"STOP: fewer than {stop['min_with_reply']} with a reply after {stop['after_reviewed']} posts. Rethink it.")
    return "\n".join(lines)
