"""nospam: answer in communities only when you have something of your own, at a pace you set yourself.

  nospam evaluate --site URL --url URL --type T --evidence M|E|D|F|N [--evidence-date YYYY-MM-DD]
                  --novelty 0-2 --usefulness 0-2 --reason "..." [--reopen "what changed"]
  nospam lint --text "..." [--site URL] [--url URL]    exits 1 when something fails
  nospam posted --url URL --text "final text" [--edited]
  nospam edited --url URL --text "new text"
  nospam review --url URL --replies N [--moderated]
  nospam reopen-site --site URL               only after you decide it
  nospam pending | summary | counter

A reply to whoever answered you ends its --url in /reply-1, /reply-2: it does not spend the limit.
Everything that is yours lives in nospam.json (or --config PATH).
"""
import argparse, datetime, re, sys
from . import config, counter, gate, lint


def _url(s):
    try:
        return gate.clean_url(s)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e))


def _text(s):
    if not s.strip():
        raise argparse.ArgumentTypeError("cannot be empty")
    return s.strip()


def _natural(s):
    n = int(s)
    if n < 0:
        raise argparse.ArgumentTypeError("cannot be negative")
    return n


def parser():
    ap = argparse.ArgumentParser(prog="nospam", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="nospam.json")
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("--site", type=_url, required=True)
    e.add_argument("--url", type=_url, required=True)
    e.add_argument("--type", choices=gate.TYPES, required=True)
    e.add_argument("--evidence", choices=gate.EVIDENCE, required=True)
    e.add_argument("--evidence-date", default="", type=lambda s: s and datetime.date.fromisoformat(s).isoformat())
    e.add_argument("--novelty", type=int, choices=(0, 1, 2), required=True)
    e.add_argument("--usefulness", type=int, choices=(0, 1, 2), required=True)
    e.add_argument("--reason", type=_text, required=True)
    e.add_argument("--reopen", type=_text)
    li = sub.add_parser("lint")
    li.add_argument("--text", type=_text, required=True)
    li.add_argument("--site", type=_url)
    li.add_argument("--url", type=_url, help="the thread, when you lint a new text for a post already out")
    for name in ("posted", "edited"):
        p = sub.add_parser(name)
        p.add_argument("--url", type=_url, required=True)
        p.add_argument("--text", type=_text, required=True)
        if name == "posted":
            p.add_argument("--edited", action="store_true")
    r = sub.add_parser("review")
    r.add_argument("--url", type=_url, required=True)
    r.add_argument("--replies", type=_natural, required=True)
    r.add_argument("--moderated", action="store_true")
    s = sub.add_parser("reopen-site")
    s.add_argument("--site", type=_url, required=True)
    for name in ("pending", "summary", "counter"):
        sub.add_parser(name)
    return ap


def main(argv=None):
    """Console entry: returns None, because a launcher turns any return value into the exit code."""
    run(argv)


def run(argv=None, now=None):
    a = parser().parse_args(argv)
    cfg = config.load(a.config)
    now = now or datetime.datetime.now()
    today, log = now.date(), cfg["log"]
    threads = gate.read(log)
    url = (getattr(a, "url", None) or "").rstrip("/")
    t = next((x for x in threads if x["url"].rstrip("/") == url), None)

    def save():
        gate.write(threads, log)
        if cfg["counter_out"]:
            with open(cfg["counter_out"], "w", encoding="utf-8") as f:
                f.write(counter.report(threads, cfg, now))

    if a.cmd == "evaluate":
        if gate.pending(threads, today, cfg):
            sys.exit("There are posts to review, new or reviewed before replies could arrive: run «pending» first.")
        if not (a.url + "/").startswith(a.site + "/"):
            sys.exit("The thread is not on that site: --url has to start with --site.")
        if (gate.is_reply(a.url) or a.url.endswith("/reply-")) and re.search(r"/reply-(?![0-9]+(?:/|$))", a.url):
            sys.exit("Mark a reply as /reply-1, /reply-2: never the person's name.")
        if gate.is_reply(a.url):
            # In chats you answer under their message, not yours: the site is what must already have your post.
            # shortcut: the code cannot see who answered you; that part is on your word.
            if not any(x["site"] == a.site and x.get("posted_on") and not gate.is_reply(x["url"]) for x in threads):
                sys.exit("A reply only follows a post of yours on that site: log that post first.")
            if any(x["url"] == gate.REPLY.sub("", a.url) and not x.get("posted_on") for x in threads):
                sys.exit("That thread was evaluated and not posted: a reply there is not answering anyone.")
        if a.evidence_date and gate.days(a.evidence_date, today) < 0:
            sys.exit("The evidence date is in the future.")
        if t and t.get("posted_on"):
            sys.exit("Already posted in that thread: once per thread.")
        if t and t["verdict"] == "quiet" and not a.reopen:
            sys.exit("That thread already said QUIET. Only again with --reopen and what changed.")
        new = {"site": a.site, "url": a.url, "type": a.type, "evidence": a.evidence, "evidence_date": a.evidence_date,
               "novelty": a.novelty, "usefulness": a.usefulness, "reason": a.reason}
        no = gate.verdict(new, threads, now, cfg)
        new.update(date=today.isoformat(), verdict="quiet" if no else "draft", because=no)
        if t:
            new["reopen"] = a.reopen
            new["attempts"] = t.pop("attempts", []) + [t]
            threads.remove(t)
        threads.append(new)
        save()
        print(new["verdict"].upper() + (" · " + "; ".join(no) if no else ""))
        return new["verdict"]
    if a.cmd == "lint":
        no = lint.problems(a.text, cfg, a.site or "", today) + lint.near_duplicates(a.text, threads, cfg, a.url or "")
        print("\n".join("✗ " + x for x in no) or "Form is fine. Now read it aloud.")
        if no:
            sys.exit(1)
        return no
    if a.cmd in ("posted", "edited", "review") and not t:
        sys.exit("That thread was never evaluated.")
    if a.cmd == "posted":
        if t.get("posted_on"):
            sys.exit("Already logged as posted.")
        if t["verdict"] != "draft":
            sys.exit("The gate said quiet.")
        # Logged even past a brake: the post is out, and losing it from the log would be worse.
        warn = gate.site_brakes(t["site"], threads, now, cfg, t["url"])
        warn += lint.brand_problems(a.text, t["site"], today, cfg["brand"])
        warn += lint.near_duplicates(a.text, threads, cfg, t["url"])
        t.update(posted_on=today.isoformat(), posted_at=now.isoformat(timespec="minutes"), text=a.text, edited=a.edited)
        save()
        print("Logged." + (" WARNING, a brake was skipped: " + "; ".join(warn) if warn else ""))
        return warn
    if a.cmd in ("edited", "review") and not t.get("posted_on"):
        sys.exit("That thread is not logged as posted.")
    if a.cmd == "edited":
        warn = lint.brand_problems(a.text, t["site"], today, cfg["brand"]) + lint.near_duplicates(a.text, threads, cfg, t["url"])
        t.setdefault("previous_texts", []).append(t["text"])
        t.update(text=a.text, edited_on=today.isoformat())
        save()
        print("Logged." + (" WARNING: " + "; ".join(warn) if warn else ""))
        return warn
    elif a.cmd == "review":
        t.update(reviewed_on=today.isoformat(), reviewed_at=now.isoformat(timespec="minutes"), replies=a.replies, moderated=a.moderated or t.get("moderated", False))
    elif a.cmd == "reopen-site":
        for x in threads:
            if x["site"] == a.site and x.get("moderated"):
                x.update(moderated=False, reopened_on=today.isoformat())
    elif a.cmd == "pending":
        for x in gate.pending(threads, today, cfg):
            print(x["posted_on"], x["url"])
        return
    elif a.cmd == "summary":
        print(gate.summary(threads, cfg, today))
        return
    elif a.cmd == "counter":
        print(counter.report(threads, cfg, now))
        return
    save()
    print("Logged.")
