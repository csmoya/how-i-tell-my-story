"""One JSON file holds everything that is yours: limits, brand, sites, channels. The engine holds none of it."""
import json, os, sys

DEFAULTS = {
    "log": "threads.json",
    "limits": {"per_burst": 3, "burst_hours": 2, "per_day": 10},
    # Sites that share a prefix (all Telegram groups) also count together: at most N different ones per burst.
    "families": [{"prefix": "https://t.me/", "max_sites_per_burst": 3}],
    "evidence_max_age_days": 30,
    "review_after_days": 7,
    # A review done sooner than this after posting is asked again: on LinkedIn every comment arrives within 48 h.
    "reply_window_hours": 48,
    "stop_rule": {"after_reviewed": 20, "min_with_reply": 3},
    # mention per site: always (your own channel) | yes | ask | no. Before silent_until, only "always" sites may name it.
    # Where the product may be named, the same message must say it is yours (EU UCPD annex I.22, FTC endorsement guides).
    "brand": {"names": [], "silent_until": "", "sites": {}, "disclosure": [
        # {name} is the product's name; {it} also «it»/«this» closing the clause. Said once, next to the first mention.
        r"\b(?:I|we|I've|we've|I have|we have) (?:built|made|wrote|created|maintain|work on) {name}",
        r"\b(?:I|we|I've|we've|I have|we have) (?:built|created) {it}", r"\b(?:I'm|Im|I am|we're|we are) building {it}",
        r"\b{name},? which (?:I|we) (?:built|made|wrote|created)\b", r"\b{name} is something (?:I|we) (?:built|made)\b",
        r"\b{name} is (?:mine|ours|my own|our own)\s*(?=[.,;:!?)]|$)", r"\b{name} \((?:mine|ours|my own|our own)\b",
        r"\b{name} is (?:my|our) (?:own )?(?:app|tool|side project|project|product|plugin|startup)\b",
        r"\b(?:my|our) (?:own )?(?:app|tool|side project|product|plugin),? {name}",
        r"\b(?:I'm|Im|I am|we're|we are) (?:the |its |one of the |a (?=co-?founder))(?:solo |indie |lead )?"
        r"(?:founder|co-?founder|maker|creator|author|dev|developer|team|people|folks)s?"
        r"(?: (?:of|behind) {it}|\s*(?=[,;:!()]|$)|\s+(?:so|btw|here)\b|\.)",
        r"\b(?:lo|la) (?:he|hemos|hice|hicimos) (?:hecho |creado |montado )?(?:yo|nosotros)\b",
        r"\bque (?:he|hemos) (?:hecho|creado|montado) (?:yo|nosotros)\b",
        r"\b(?:es|son) (?:mío|mía|mio|mia|nuestro|nuestra)\s*(?=[.,;:!?)]|$)", r"\b{name} es (?:mío|mía|mio|mia)\b",
        r"\b(?:he|hemos|hice|hicimos|creé|cree|monté|programé) (?:creado |hecho |montado )?{name}",
        r"\b(?:soy|somos) (?:el |la |los |las |su |sus |uno de los )?(?:autor|autora|creador|creadora|fundador|fundadora|"
        r"creadores|fundadores|dev|desarrollador|desarrolladora|equipo)(?: (?:de|detrás de|detras de) {it}|\s*(?=[,;:!)]|$)|\.)",
        r"\bes mi (?:app|herramienta|proyecto|plugin|producto)\s*(?=[:.,;!)]|$)"]},
    "lint": {
        "max_numbers": 1,
        "short_words": 9,
        "short_run": 3,
        "max_similarity": 0.6,  # share of the draft's words, in order, taken from one of your posts; real retellings stayed under 0.45
        "min_words_similar": 12,  # shorter drafts ("same here", "thanks!") are not copy-paste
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
