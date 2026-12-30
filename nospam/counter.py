"""Posts per channel and day, from the log and the channel list, so you start with the channels that have the fewest."""
import datetime
from . import gate


def short(d):
    return f"{d:%b} {d.day}"


def table(head, rows):
    cell = lambda c: str(c).replace("|", "/").replace("\n", " ")
    return ["| " + " | ".join(map(cell, r)) + " |" for r in [head, ["---"] * len(head), *rows]] + [""]


def effect(xs, today, cfg):
    return len(xs), gate.rate(gate.closed(xs, today, cfg))


def report(threads, cfg, now):
    today = now.date()
    week = [today - datetime.timedelta(days=i) for i in range(6, -1, -1)]
    pub = [x for x in threads if x.get("posted_on")]
    channels = list(cfg["channels"])
    known = {c["site"] for c in channels if c["site"]}
    # A site with no channel row still shows, so no post drops out of the count.
    channels += [{"network": "No row", "name": s, "site": s, "status": "active", "note": "Add it to channels"}
                 for s in sorted({x["site"] for x in pub} - known)]
    of = lambda c: [x for x in pub if c["site"] and x["site"] == c["site"]]
    on = lambda xs, d: sum(x["posted_on"] == d.isoformat() for x in xs)
    inside = [c for c in channels if c["status"] != "not joined"]

    def free(c):
        if c["status"] == "stopped":
            return "Stopped"
        brakes = gate.site_brakes(c["site"], threads, now, cfg)
        if not brakes:
            return "Yes"
        if "free tomorrow" in brakes[0]:
            return "Tomorrow"
        return "From " + brakes[0][-5:] if "free at" in brakes[0] else "Stopped"

    lim = cfg["limits"]
    out = ["# Channel counter", "",
           f"Updated {today.isoformat()} at {now:%H:%M}. Limit: {lim['per_burst']} posts you start every "
           f"{lim['burst_hours']} hours and {lim['per_day']} a day per channel; replies to whoever answers you do not count.", "",
           "## Posts per channel and day", ""]
    rows = [[c["network"], c["name"], *[on(of(c), d) or "·" for d in week], len(of(c)), free(c)] for c in inside]
    rows.append(["**Total**", "", *[on(pub, d) or "·" for d in week], len(pub), ""])
    out += table(["Network", "Channel", *map(short, week), "Total", "Can post now?"], rows)
    out += ["## What works", "",
            f"«With a reply» counts only posts at least {cfg['review_after_days']} days old, which all had to be reviewed; "
            "the range is where the true rate likely sits (95%). Ranges that overlap are not a difference.", ""]
    head = ["Posted", f"With a reply, {cfg['review_after_days']}+ days old"]
    out += table(["Channel", *head], [[c["name"], *effect(of(c), today, cfg)] for c in inside if of(c)])
    out += table(["Type", *head],
                 [[t, *effect(xs, today, cfg)] for t in gate.TYPES if (xs := [x for x in pub if x["type"] == t])])
    out += ["## Notes per channel", ""] + [f"- **{c['name']}** ({c['network']}): {c['note']}"
                                            for c in inside if c.get("note")] + [""]
    out += ["## Not joined yet", ""] + [f"- **{c['name']}** ({c['network']}): {c.get('note', '')}"
                                         for c in channels if c["status"] == "not joined"] + [""]
    out += ["## Every post", ""]
    for c in channels:
        if of(c):
            out += [f"### {c['name']} ({c['network']})", ""]
            for x in sorted(of(c), key=lambda x: x.get("posted_at") or x["posted_on"], reverse=True):
                seen = f"{x['replies']} replies" if x.get("reviewed_on") else "not reviewed"
                mark = " · edited later" if x.get("previous_texts") else ""
                mark += " · deleted or warned" if x.get("moderated") else ""
                text = " ".join((x.get("text") or "(no text saved)").split())
                out += [f"- [{x['posted_on']}]({x['url']}) · {x['type']} · {seen}{mark}. {text}"]
            out += [""]
    return "\n".join(out)
