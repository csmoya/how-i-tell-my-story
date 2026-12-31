"""Does it read like a person telling it, and does it name the product where it should not? Form only: read it aloud."""
import collections, datetime, re, unicodedata

# "between 2 and 4" and "4 to 6" are one number; Qwen3 or M4 are not numbers.
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?:\s*(?:y|a|to|and|-)\s*\d+(?:[.,]\d+)*)?")


def sentences(t):
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


def name_re(n):
    """Acme Notes also as acme notes, AcmeNotes, Acme-Notes, #acme_notes, acmenotes.io; never across a sentence.
    It errs towards seeing the name: a false alarm costs a look, a miss breaks the silence."""
    parts = [re.escape(p) for p in re.split(r"[\s\-_.]+", n) if p]
    return r"(?<!\w)" + r"(?:\s+|[_-]|\.(?!\s))?".join(parts) + r"(?!\w)"


def plain(text):
    # Fullwidth letters, curly apostrophes, zero-width spaces. shortcut: not Cyrillic homoglyphs.
    text = unicodedata.normalize("NFKC", text).replace("\u2019", "'")
    return re.sub("[\u200b-\u200d\ufeff]", "", text)


def mentions(text, names):
    t = plain(text)
    return [n for n in names if re.search(name_re(n), t, re.I)]


def brand_problems(text, site, today, brand):
    named = mentions(text, brand["names"])
    # The longest key that the site sits under: …/111 does not cover …/1112, and r/acme beats r/.
    keys = [k for k in brand["sites"] if site and (site + "/").startswith(k.rstrip("/").lower() + "/")]
    policy = brand["sites"][max(keys, key=len)] if keys else "ask"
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
    """Said once, in the sentence that first names it or the next one."""
    end = r"(?=\s*(?:[^\w\s]|$)|\s+(?:for|para|because|so|btw|lol|myself|ourselves|yo|solo|sola|and|y)\b)"
    name = "(?:" + "|".join(name_re(n) for n in named) + ")"
    it = "(?:" + name + "|it|this)"
    ss = sentences(plain(text))
    first = next((i for i, s in enumerate(ss) if mentions(s, named)), None)
    # «Not that I built it», «no es mío», «I wish I made it»: a negation is not a disclosure.
    no = re.compile(r"\b(?:not|no|never|wish|nunca|ni)\b|n't\b", re.I)
    return first is not None and any(
        not no.search(s) and re.search(p.replace("{name}", name).replace("{it}", it).replace("{end}", end), s, re.I)
        for p in patterns for s in ss[first:first + 2])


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
            theirs = words(old or "")
            if sum((collections.Counter(mine) & collections.Counter(theirs)).values()) < top * len(mine) - 1e-9:
                continue  # even every shared word could not reach the threshold
            taken = in_order(mine, theirs) / len(mine)
            if taken >= top - 1e-9:
                return [f"{taken:.0%} of it is what you posted in {x['url']}: tell it anew"]
    return []


def in_order(a, b):
    """Longest run of shared words in the same order, gaps allowed (longest common subsequence)."""
    row = [0] * (len(b) + 1)
    for w in a:
        prev = 0
        for j, v in enumerate(b, 1):
            prev, row[j] = row[j], prev + 1 if w == v else max(row[j], row[j - 1])
    return row[-1]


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
