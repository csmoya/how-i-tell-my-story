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
        # {name} is the product's name, {it} also «it»/«this», {end} the end of the clause (punctuation, emoji,
        # «for», «btw»…): «I made it to the meetup», «I made X work with Y» are not authorship. Said once, next to
        # the first mention; a sentence with a negation never counts.
        r"(?:^|\b(?:I|we|I've|Ive|we've|I have|we have) )(?:built|created|coded|developed|wrote) {it}{end}",
        r"\b(?:I|we|I've|Ive|we've|I have|we have) (?:made|maintain|run) {name}{end}",
        r"\b(?:I|we) work on {name}{end}", r"(?:^|\W)made (?:it|this) (?:myself|ourselves)\b",
        r"\((?:I|we) (?:made|built) it\)", r"\b(?:I'm|Im|I am|we're|we are) building {it}{end}",
        r"\b{name},? which (?:I|we) (?:built|made|wrote|created|developed)\b",
        r"\b{name} is something (?:I|we) (?:built|made)\b",
        r"\b(?:{name} is|it's|its|it is|that's) (?:mine|ours){end}",
        r"\b(?:{name} is|it's|its|it is) (?:my|our) (?:own )?(?:app|tool|side project|project|product|plugin|startup){end}",
        r"\((?:disclaimer: |disclosure: )?(?:mine|my app|my tool|my own tool|my project|my side project)\)",
        r"\b(?:disclaimer|disclosure): (?:mine|it's mine|it's my \w+|(?:I|we) (?:built|made|created|work on|maintain)\b)",
        r"\b{name}, (?:my|our) (?:own )?(?:app|tool|side project|project|product|plugin),",
        r"\b(?:my|our|mi) (?:own )?(?:app|tool|side project|herramienta|proyecto),? {name},",
        r"\b(?:I'm|Im|I am|we're|we are) (?:the |its |one of the |a (?=co-?founder))(?:solo |indie |lead )?"
        r"(?:founder|co-?founder|maker|creator|author|dev|developer)s?(?: (?:of|behind) {it}|{end}|\.)",
        r"\b(?:I'm|Im|I am|we're|we are) (?:the |one of the )?(?:team|people|folks) (?:behind|that built|who built) {it}",
        r"\b(?:lo|la) (?:he|hemos|e|hice|hicimos) (?:hecho |creado |montado |desarrollado |programado )?(?:yo|nosotros){end}",
        r"\b(?:lo|la) (?:desarrollé|programé|creé|monté) (?:yo|nosotros){end}",
        r"\bque (?:he|hemos) (?:hecho|creado|montado|desarrollado) (?:yo|nosotros)\b",
        r"\b(?:es|son) (?:mío|mía|mio|mia|nuestro|nuestra){end}",
        r"\b{name} es (?:una |un )?(?:app |herramienta |proyecto )?(?:mío|mía|mio|mia|nuestro|nuestra){end}",
        r"\b(?:he|hemos|hice|hicimos|creé|cree|desarrollé|programé) (?:creado |hecho |desarrollado |programado )?{name}{end}",
        r"\b(?:soy|somos) (?:el |la |los |las |su |sus |uno de los )?(?:autor|autora|creador|creadora|fundador|fundadora|"
        r"creadores|fundadores|dev|desarrollador|desarrolladora)(?: (?:de|detrás de|detras de) {it}|{end}|\.)",
        r"\b(?:soy|somos) (?:el |parte del )?equipo (?:detrás de|detras de|de) {it}",
        r"\bes mi (?:app|herramienta|proyecto|plugin|producto){end}"]},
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
