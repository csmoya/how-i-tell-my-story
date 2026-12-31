"""Does it read like a person telling it, and does it name the product where it should not? Form only: read it aloud."""
import datetime, difflib, re, unicodedata

# "between 2 and 4" and "4 to 6" are one number; Qwen3 or M4 are not numbers.
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?:\s*(?:y|a|to|and|-)\s*\d+(?:[.,]\d+)*)?")


def sentences(t):
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


def name_re(n):
    """Acme Notes also as AcmeNotes, Acme-Notes, #acme_notes, acmenotes.io."""
    parts = [re.escape(p) for p in re.split(r"[\s\-_.]+", n) if p]
    return r"(?<!\w)" + r"[\s\-_.]*".join(parts) + r"(?!\w)"


def plain(text):
    return unicodedata.normalize("NFKC", text)  # fullwidth and other look-alike forms; shortcut: not Cyrillic homoglyphs


def mentions(text, names):
    return [n for n in names if re.search(name_re(n), plain(text), re.I)]


def brand_problems(text, site, today, brand):
    named = mentions(text, brand["names"])
    policy = next((v for k, v in brand["sites"].items() if site and site.startswith(k)), "ask")
    if not named or policy == "always":  # your own channels: the silence is for other people's communities
        return []
    if brand["silent_until"] and today < datetime.date.fromisoformat(brand["silent_until"]):
        return [f"names {', '.join(named)} before {brand['silent_until']}: no mentions in communities until then"]
    if policy != "yes":
        return [f"names {', '.join(named)} on a site whose rules say «{policy}»: answer without the product"]
    if not disclosed(text, named, brand["disclosure"]):
        return [f"names {', '.join(named)} without saying it is yours, next to the name: «I built it», «lo he hecho yo»"]
    return []


def disclosed(text, named, patterns):
    """Every sentence that names it has the disclosure in it or in the sentence next to it."""
    it = "(?:" + "|".join([name_re(n) for n in named] + ["it", "this", "that", "lo", "esto"]) + ")"
    ss = sentences(plain(text))
    says = [any(re.search(p.replace("{it}", it), s, re.I) for p in patterns) for s in ss]
    return all(any(says[max(0, i - 1):i + 2]) for i, s in enumerate(ss) if mentions(s, named))


def near_duplicates(text, threads, cfg, skip=""):
    """A post that retells another one word for word, in another place, is what spam filters look for."""
    words = lambda t: re.findall(r"\w+", t.lower())
    mine, top = words(text), cfg["lint"]["max_similarity"]
    if len(mine) < cfg["lint"]["min_words_similar"]:
        return []
    # shortcut: compares with every post you made, fine for thousands; index by words past that.
    for x in threads:
        if not x.get("posted_on") or x["url"] == skip:
            continue
        for old in [x.get("text")] + x.get("previous_texts", []):
            s = difflib.SequenceMatcher(None, mine, words(old or ""), autojunk=False)
            if s.quick_ratio() * (len(mine) + len(s.b)) / 2 < top * len(mine):
                continue  # even every shared word could not reach the threshold
            taken = sum(b.size for b in s.get_matching_blocks()) / len(mine)
            if taken >= top:
                return [f"{taken:.0%} of it is what you posted in {x['url']}: tell it anew"]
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
