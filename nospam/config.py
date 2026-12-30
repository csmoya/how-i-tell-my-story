"""One JSON file holds everything that is yours: limits, brand, sites, channels. The engine holds none of it."""
import json, os, sys

DEFAULTS = {
    "log": "threads.json",
    "limits": {"per_burst": 3, "burst_hours": 2, "per_day": 10},
    # Sites that share a prefix (all Telegram groups) also count together: at most N different ones per burst.
    "families": [{"prefix": "https://t.me/", "max_sites_per_burst": 3}],
    "evidence_max_age_days": 30,
    "review_after_days": 7,
    "stop_rule": {"after_reviewed": 20, "min_with_reply": 3},
    # mention per site: always (your own channel) | yes | ask | no. Before silent_until, only "always" sites may name it.
    # Where the product may be named, the same message must say it is yours (EU UCPD annex I.22, FTC endorsement guides).
    "brand": {"names": [], "silent_until": "", "sites": {}, "disclosure": [
        r"\bI (?:built|made|wrote|created|run|maintain)\b", r"\bmy (?:own )?(?:tool|app|product|project|plugin|startup)\b",
        r"\b(?:lo|la) (?:he )?(?:hecho|hice|creado|creé|montado|monté) yo\b",
        r"\bmi (?:propia |propio )?(?:herramienta|app|producto|proyecto|plugin)\b",
        r"\b(?:soy|somos) (?:el |la |los )?(?:autor|autora|creador|creadora|fundador|fundadora|creadores|fundadores)\b",
        r"\bdisclosure\b"]},
    "lint": {
        "max_numbers": 1,
        "short_words": 9,
        "short_run": 3,
        "max_similarity": 0.6,  # share of words in the same order as one of your posts; real retellings stayed under 0.45
        "report_phrases": [r"small (?:sample|test)[,.]", r"so treat it as a hint", r"p\s*=\s*0", r"muestra pequeña"],
    },
    "channels": [],
    "counter_out": "",
}


def load(path):
    cfg = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULTS.items()}
    if path and os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                mine = json.load(f)
        except ValueError as e:
            sys.exit(f"{path} is not valid JSON: {e}")
        for k, v in mine.items():
            cfg[k] = {**cfg[k], **v} if isinstance(cfg.get(k), dict) and isinstance(v, dict) else v
    base = os.path.dirname(os.path.abspath(path)) if path else os.getcwd()
    for k in ("log", "counter_out"):
        if cfg[k]:
            cfg[k] = os.path.join(base, os.path.expanduser(cfg[k]))
    return cfg
