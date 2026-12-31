"""Does it read like a person telling it, and does it name the product where it should not? Form only: read it aloud."""
import collections, datetime, re, unicodedata

# "between 2 and 4" and "4 to 6" are one number; Qwen3 or M4 are not numbers.
NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)*(?:\s*(?:y|a|to|and|-)\s*\d+(?:[.,]\d+)*)?")


def sentences(t):
    return [s for s in re.split(r"(?<=[.!?])\s+", t.strip()) if s]


def name_re(n):
    """Acme Notes also as acme notes, AcmeNotes, Acme-Notes, #acme_notes, acmenotes.io; never across a sentence.
    It errs towards seeing the name: a false alarm costs a look, a miss breaks the silence."""
    parts = [re.escape(p) for p in re.split(r"[\s\-_.]+", plain(n)) if p]  # «Acme Notes™» in the config too
    # Edges: no letter or digit around it; an underscore may touch it («Acme Notes＿»).
    return r"(?<![^\W_])" + r"(?:\s*[_\-\u2010-\u2015]+\s*|\s+|\.(?!\s))?".join(parts) + r"(?![^\W_])"


def plain(text):
    # Fullwidth letters, curly apostrophes, zero-width spaces. shortcut: not Cyrillic homoglyphs.
    # ´ first: NFKC would split it into a space and an accent.
    # Symbols (™ ® 🄬 Ⓐ ₹ emoji…) become «·» before NFKC, which would turn them into letters glued to the name;
    # «·» is not a space, so «memory 🧠 brain» is not the name and an emoji still counts as a character.
    text = re.sub("[\u2018\u2019\u02bc`\u00b4]", "'", text)
    text = "".join("\u00b7" if unicodedata.category(c) in ("So", "Sc", "Sk") else c for c in text)  # Sk: ¨ ˜ ¸
    # Accents dropped on both sides (names and phrases go through here too): «Acme\u0301» is still Acme.
    text = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", text))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub("[\u00ad\u200b-\u200d\u2060\ufeff]", "", text)  # soft hyphen and other invisibles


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
        return [f"names {', '.join(named)} without one of your phrases next to it: " + ", ".join(f"«{p}»" for p in brand["disclosure"])]
    return []


def disclosed(text, named, phrases):
    """One of your phrases, as whole words, within 200 characters before or after the first mention.
    Characters, not sentences: «e.g.», «...» or an emoji with a full stop do not move it."""
    norm = lambda t: " ".join(plain(t).lower().split())
    t = norm(text)
    m = min((m for m in (re.search(name_re(n), t, re.I) for n in named) if m), key=lambda m: m.start(), default=None)
    if not m:
        return False
    # Whole words are judged on the full text, then the whole phrase must fall inside the span.
    return any(m.start() - 200 <= f.start() and f.end() <= m.end() + 200
               for p in phrases for f in re.finditer(r"(?<!\w)" + re.escape(norm(p)) + r"(?!\w)", t))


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
