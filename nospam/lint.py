"""Does it read like a person telling it, and does it name the product where it should not? Form only: read it aloud."""
import datetime, difflib, re

# "between 2 and 4" and "4 to 6" are one number; Qwen3 or M4 are not numbers.
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?:\s*(?:y|a|to|and|-)\s*\d+(?:[.,]\d+)*)?")


def sentences(t):
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


def mentions(text, names):
    return [n for n in names if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text, re.I)]


def brand_problems(text, site, today, brand):
    named = mentions(text, brand["names"])
    policy = next((v for k, v in brand["sites"].items() if site and site.startswith(k)), "ask")
    if not named or policy == "always":  # your own channels: the silence is for other people's communities
        return []
    if brand["silent_until"] and today < datetime.date.fromisoformat(brand["silent_until"]):
        return [f"names {', '.join(named)} before {brand['silent_until']}: no mentions in communities until then"]
    if policy != "yes":
        return [f"names {', '.join(named)} on a site whose rules say «{policy}»: answer without the product"]
    if not any(re.search(p, text, re.I) for p in brand["disclosure"]):
        return [f"names {', '.join(named)} without saying it is yours: add «I built it» or «lo he hecho yo» in this message"]
    return []


def near_duplicates(text, threads, cfg):
    """A post that retells another one word for word, in another place, is what spam filters look for."""
    words = lambda t: re.findall(r"\w+", t.lower())
    mine, top = words(text), cfg["lint"]["max_similarity"]
    # shortcut: compares with every post you made, fine for thousands; index by words past that.
    for x in threads:
        if x.get("text") and x.get("posted_on"):
            s = difflib.SequenceMatcher(None, mine, words(x["text"]), autojunk=False)
            if s.real_quick_ratio() >= top and s.quick_ratio() >= top and s.ratio() >= top:
                return [f"{s.ratio():.0%} like what you posted in {x['url']}: tell it anew"]
    return []


def problems(text, cfg, site="", today=None):
    lint, no = cfg["lint"], []
    found = NUMBER.findall(text)
    if len(found) > lint["max_numbers"]:
        no.append(f"{len(found)} numbers ({', '.join(x.strip(' .,') for x in found)}): keep {lint['max_numbers']} at most, "
                  "tell the rest in words")
    for p in lint["report_phrases"]:
        if m := re.search(p, text, re.I):
            no.append(f"report phrase: «{m.group(0)}»")
            break
    if re.match(r"(?:On|Sobre) [^.?!]{3,60}:", text):
        no.append("opens with the topic and a colon, like minutes")
    run = 0
    for s in sentences(text):
        run = run + 1 if len(s.split()) <= lint["short_words"] else 0
        if run == lint["short_run"]:
            no.append(f"{lint['short_run']} short sentences in a row: join them with because, so, but")
            break
    return no + brand_problems(text, site, today or datetime.date.today(), cfg["brand"])
