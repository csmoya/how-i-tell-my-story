import contextlib, datetime, io, json, os, tempfile, unittest
from nospam import cli, config, counter, gate, lint

D = lambda y, m, d, h=12, mi=0: datetime.datetime(y, m, d, h, mi)
TODAY = D(2026, 12, 24)
U = "https://x.com/"
SITE = {"g": "https://x.com", "other": "https://x.com/k2"}  # every test url starts with its site
L = "I keep one line per project in the file and Claude reads it before it starts."


class Gate(unittest.TestCase):
    """The order matters: one log, one story, like the real one."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.cfg_path = os.path.join(self.dir, "nospam.json")
        self.cfg = config.load(self.cfg_path)

    def run_(self, *argv, now=TODAY):
        with contextlib.redirect_stdout(io.StringIO()):
            return cli.run(["--config", self.cfg_path, *argv], now)

    def ev(self, url, type_="answers", e="E", n=1, u=2, f="2026-12-20", site="g", now=TODAY, reopen=None):
        extra = ["--reopen", reopen] if reopen else []
        return self.run_("evaluate", "--site", SITE[site], "--url", U + url, "--type", type_, "--evidence", e,
                         "--novelty", str(n), "--usefulness", str(u), "--reason", "r", "--evidence-date", f, *extra, now=now)

    def post(self, url, text, now=TODAY):
        return self.run_("posted", "--url", U + url, "--text", text, now=now)

    def fails(self, f):
        try:
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                f()
        except SystemExit as e:
            return bool(e.code)
        return False

    def log(self):
        return gate.read(self.cfg["log"])

    def brakes(self, site, threads, now, url=""):
        return gate.site_brakes(site, threads, now, self.cfg, url)

    def test_story(self):
        self.assertEqual(self.ev("a"), "draft")
        self.assertEqual(self.ev("b", n=0), "quiet")
        self.assertTrue(self.fails(lambda: self.ev("b", n=2)))            # no retrying until it passes
        self.assertEqual(self.ev("b", n=2, reopen="the thread changed"), "draft")
        self.assertEqual(len(next(x for x in self.log() if x["url"] == U + "b")["attempts"]), 1)
        self.assertEqual(self.ev("c", n=1, u=1), "quiet")
        self.assertEqual(self.ev("d", f=""), "quiet")                      # undated evidence
        self.assertEqual(self.ev("e", e="D", n=2), "quiet")                # reasoning that answers
        self.assertEqual(self.ev("e2", "nuances", e="D", n=2, f=""), "draft")
        self.assertEqual(self.ev("f", e="F"), "quiet")                     # encyclopedia
        self.assertEqual(self.ev("f2", "refutes", e="F"), "draft")
        self.assertEqual(self.ev("f3", "refutes", e="E"), "quiet")
        self.assertEqual(self.ev("h", f="2026-10-01"), "quiet")            # old evidence
        self.assertTrue(self.fails(lambda: self.ev("i", f="2030-01-01")))  # future date
        self.assertTrue(self.fails(lambda: self.run_("evaluate", "--site", SITE["g"], "--url", "fb", "--type", "nothing",
                                                     "--evidence", "N", "--novelty", "0", "--usefulness", "0", "--reason", "r")))
        self.assertEqual(self.ev("p2"), "draft")
        self.assertEqual(self.ev("p3"), "draft")
        self.assertEqual(self.post("a?comment_id=1", L), [])          # the query string does not count
        self.assertTrue(self.fails(lambda: self.ev("a")))                  # once per thread
        self.assertTrue(self.fails(lambda: self.post("a", "again")))
        self.assertEqual(self.ev("k2", site="other"), "draft")
        self.assertIn("100% of it is what you posted", self.post("k2", L)[0])
        self.assertEqual(self.post("p2", "two", D(2026, 12, 24, 12)), [])
        self.assertEqual(self.post("p3", "three", D(2026, 12, 24, 13)), [])
        self.assertIn("free at 14:00", self.brakes(SITE["g"], self.log(), D(2026, 12, 24, 13))[0])
        self.assertEqual(self.brakes(SITE["g"], self.log(), D(2026, 12, 24, 14)), [])
        self.assertEqual(self.brakes(SITE["other"], self.log(), D(2026, 12, 24, 14)), [])
        self.assertTrue(self.fails(lambda: self.ev("z", now=D(2026, 12, 31))))  # pending before new
        for u in ("a", "k2", "p2", "p3"):
            self.run_("review", "--url", U + u, "--replies", "0", *(["--moderated"] if u == "a" else []), now=D(2027, 1, 3))
        self.run_("review", "--url", U + "a", "--replies", "1", now=D(2027, 1, 3))
        self.assertEqual(self.ev("z", f="2027-01-20", now=D(2027, 2, 1)), "quiet")  # still stopped
        self.run_("reopen-site", "--site", SITE["g"], now=D(2027, 2, 1))
        self.assertEqual(self.ev("z2", f="2027-01-20", now=D(2027, 2, 1)), "draft")
        self.assertTrue(self.fails(lambda: self.run_("review", "--url", U + "a", "--replies", "-5")))
        self.run_("edited", "--url", U + "k2", "--text", "new", now=D(2027, 2, 1))
        k2 = next(x for x in self.log() if x["url"] == U + "k2")
        self.assertEqual((k2["text"], k2["previous_texts"], k2["posted_on"]), ("new", [L], "2026-12-24"))
        self.assertIn("of it is what you posted", self.run_("edited", "--url", U + "p2", "--text", L, now=D(2027, 2, 1))[0])
        self.assertIn("edited before posting 0 · after 2", gate.summary(self.log(), self.cfg, datetime.date(2027, 2, 1)))
        self.assertTrue(self.fails(lambda: self.run_("edited", "--url", U + "z2", "--text", "x")))

    def test_families_day_cap_and_replies(self):
        tg = [{"site": f"https://t.me/{g}", "posted_on": "2026-12-24", "posted_at": f"2026-12-24T{h}"}
              for g, h in (("a", "10:00"), ("b", "10:20"), ("c", "10:40"), ("a", "10:50"))]
        tel = lambda g, h, m=0, xs=tg: self.brakes(f"https://t.me/{g}", xs, D(2026, 12, 24, h, m))
        self.assertIn("free at 12:20", tel("d", 11)[0])        # a fourth group waits for the first to expire
        self.assertEqual(tel("a", 11) + tel("d", 12, 20) + tel("d", 11, 0, tg[:2]), [])
        self.assertEqual(self.brakes("https://forum", tg, D(2026, 12, 24, 11)), [])
        ten = [{"site": "s", "posted_on": "2026-12-24"}] * 10
        self.assertIn("free tomorrow", self.brakes("s", ten, D(2026, 12, 24, 23))[0])
        self.assertEqual(self.brakes("s", ten[1:], D(2026, 12, 24, 23)) + self.brakes("s", ten, D(2026, 12, 25, 0)), [])
        replies = [{**x, "url": f"https://f/{i}/reply-1"} for i, x in enumerate(ten)]
        self.assertEqual(self.brakes("s", replies, D(2026, 12, 24, 23)), [])               # replying spends nothing
        self.assertEqual(self.brakes("s", ten, D(2026, 12, 24, 23), "https://f/9/reply-2"), [])
        self.assertTrue(self.brakes("s", [{**ten[0], "moderated": True}], D(2026, 12, 24, 23), "https://f/9/reply-1"))
        self.assertFalse(gate.is_reply("https://forum/t/reply-templates-plugin/123"))  # a slug is not a reply
        old = [{**x, "url": f"https://f/{i}/reply-ana"} for i, x in enumerate(ten)]     # logs from before numbers
        self.assertEqual(self.brakes("s", old, D(2026, 12, 24, 23)), [])

    def test_replies_carry_a_number_and_follow_your_thread(self):
        self.assertTrue(self.fails(lambda: self.ev("t/reply-ana")))      # their name stays out of your log
        self.assertTrue(self.fails(lambda: self.ev("t/reply-ana/reply-2")))
        self.assertTrue(self.fails(lambda: self.ev("t/reply-")))
        self.assertTrue(self.fails(lambda: self.ev("t/reply-1")))        # no post of yours on that site to reply to
        self.assertEqual(self.ev("t"), "draft")
        self.post("t", "first")
        for i, h in enumerate((10, 11, 12)):
            self.ev(f"u{i}", now=D(2026, 12, 24, h)); self.post(f"u{i}", f"post {i}", D(2026, 12, 24, h))
        self.assertEqual(self.ev("v", now=D(2026, 12, 24, 12, 30)), "quiet")             # the burst is spent
        self.assertEqual(self.ev("t/reply-1", now=D(2026, 12, 24, 12, 30)), "draft")     # answering back is not
        self.assertEqual(self.ev("w", n=0), "quiet")
        self.assertTrue(self.fails(lambda: self.ev("w/reply-1")))       # a QUIET does not come back as a reply
        self.assertTrue(self.fails(lambda: self.run_("evaluate", "--site", SITE["g"] + "/u", "--url", U + "u0/1",
                                                     "--type", "answers", "--evidence", "E", "--evidence-date", "2026-12-20",
                                                     "--novelty", "1", "--usefulness", "2", "--reason", "r")))  # u is not u0
        self.assertTrue(self.fails(lambda: self.run_("evaluate", "--site", SITE["g"], "--url", "https://other.com/x/reply-1",
                                                     "--type", "answers", "--evidence", "E", "--evidence-date", "2026-12-20",
                                                     "--novelty", "1", "--usefulness", "2", "--reason", "r")))  # not on that site
        self.assertIn(self.ev("t/reply-templates-plugin/1234", now=D(2026, 12, 24, 15)), ("draft", "quiet"))  # a slug is fine

    def test_stop_rule_and_closed_posts(self):
        rev = [{"verdict": "draft", "posted_on": "2026-12-01", "reviewed_on": "2026-12-08", "replies": 0}] * 20
        day = datetime.date(2026, 12, 10)
        self.assertIn("STOP", gate.summary(rev, self.cfg, day))
        self.assertNotIn("STOP", gate.summary(rev[:19], self.cfg, day))
        # Reviewed early because a reply notified you: shown apart, never in the rate or the stop rule.
        early = [{**rev[0], "posted_on": "2026-12-09", "reviewed_on": "2026-12-09", "replies": 1}] * 30
        s = gate.summary(rev[:19] + early, self.cfg, day)
        self.assertIn("0 of 19 (0%–17%); 30 reviewed earlier do not count yet", s)

    def test_wilson(self):
        self.assertEqual([round(v, 2) for v in gate.wilson(6, 20)], [0.15, 0.52])   # Brown, Cai & DasGupta 2001
        self.assertEqual(gate.wilson(0, 0), (0.0, 1.0))
        self.assertEqual(gate.rate([]), "none yet")

    def test_reviews_before_48_hours_are_asked_again(self):
        x = {"verdict": "draft", "posted_on": "2026-12-01", "posted_at": "2026-12-01T12:00", "reviewed_on": "2026-12-01",
             "reviewed_at": "2026-12-01T18:00", "replies": 1}
        day = datetime.date(2026, 12, 8)
        self.assertEqual((gate.pending([x], day, self.cfg), gate.closed([x], day, self.cfg)), ([x], []))
        later = {**x, "reviewed_on": "2026-12-04", "reviewed_at": "2026-12-04T09:00"}
        self.assertEqual((gate.pending([later], day, self.cfg), gate.closed([later], day, self.cfg)), ([], [later]))
        self.assertEqual(gate.closed([{**later, "posted_at": None, "reviewed_at": None}], day, self.cfg), [later | {"posted_at": None, "reviewed_at": None}])
        legacy = {**x, "posted_at": "2026-12-01T20:00", "reviewed_on": "2026-12-03", "reviewed_at": None}  # before reviewed_at existed
        self.assertEqual(gate.pending([legacy], day, self.cfg), [])


class Entry(unittest.TestCase):
    def test_success_exits_zero(self):
        import subprocess, sys
        d = tempfile.mkdtemp()
        cmd = [sys.executable, "-c", "from nospam.cli import main; import sys; sys.exit(main(sys.argv[1:]))",
               "--config", os.path.join(d, "nospam.json")]
        root = os.path.join(os.path.dirname(__file__), "..")
        self.assertEqual(subprocess.run(cmd + ["lint", "--text", "It works for me."], cwd=root, capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run(cmd + ["lint", "--text", "1 and 2. 3 and 4."], cwd=root, capture_output=True).returncode, 1)


class Lint(unittest.TestCase):
    cfg = config.load(None)

    def test_form(self):
        p = lambda t: lint.problems(t, self.cfg)
        self.assertTrue(p("I tested 47 questions and found 38% of them."))
        self.assertTrue(p("It works. I tried it twice. It never failed."))
        self.assertTrue(p("It found it every time. Small sample, one client."))
        self.assertTrue(p("On git push: I'd look at what it carries."))
        self.assertFalse(p("Los subtítulos salieron entre 2 y 4 segundos tarde, así que tuve que rehacerlo con Qwen3."))
        self.assertFalse(p("Busco con unas palabras y la nota está escrita con otras. ¿A vosotros qué os funciona?"))

    def test_near_duplicates(self):
        old = [{"url": "https://a/1", "posted_on": "2026-12-20",
                "text": "I keep one line per project in the file and Claude reads it before it starts."}]
        d = lambda t: lint.near_duplicates(t, old, self.cfg)
        self.assertIn("of it is what you posted in https://a/1", d("I keep one line per project in that file, and Claude reads it before starting.")[0])
        self.assertEqual(d("Mine is a list: one line per lesson, and new ones go at the bottom."), [])
        self.assertEqual(lint.near_duplicates("Same here.", [{**old[0], "text": "Same here."}], self.cfg), [])  # too short to be copy-paste
        excerpt = "one line per project in the file and Claude reads it before it starts"   # all of it comes from the old post
        self.assertTrue(d(excerpt + " every time."))
        edited = [{**old[0], "text": "something else entirely", "previous_texts": [old[0]["text"]]}]
        self.assertTrue(lint.near_duplicates(old[0]["text"], edited, self.cfg))   # what you said before an edit counts too
        src = [{"url": "https://a/2", "posted_on": "2026-12-20", "text": " ".join(f"w{i}" for i in range(27))}]
        draft = " ".join([f"w{i}" for i in range(12)] + [f"n{i}" for i in range(8)])   # exactly 60 % taken, in order
        self.assertTrue(lint.near_duplicates(draft, src, self.cfg))
        moved = " ".join([f"n{i}" for i in range(8)] + [f"w{i}" for i in range(12)])   # the same words, moved to the end
        self.assertTrue(lint.near_duplicates(moved, src, self.cfg))
        self.assertEqual(lint.in_order("a b c d".split(), "x a y c d".split()), 3)
        self.assertEqual(lint.near_duplicates("x", [{**old[0], "posted_on": None}], self.cfg), [])  # drafts do not count

    def test_brand(self):
        brand = {**self.cfg["brand"], "names": ["Acme", "acme.io"], "silent_until": "2027-02-01",
                 "sites": {"https://ok.com": "yes", "https://strict.com": "no", "https://mine.com": "always",
                           "https://g.com/r": "no", "https://g.com/r/acme/": "always", "https://g.com/111": "yes"}}
        day = datetime.date(2027, 3, 1)
        self.assertEqual(lint.brand_problems("Acme", "https://g.com/r/acme", day, brand), [])          # longest key wins
        self.assertIn("«no»", lint.brand_problems("Acme", "https://g.com/r/other", day, brand)[0])
        self.assertIn("«ask»", lint.brand_problems("Acme", "https://g.com/1112", day, brand)[0])    # …/111 is not …/1112
        b = lambda t, site, day: lint.brand_problems(t, site, datetime.date.fromisoformat(day), brand)
        self.assertIn("before 2027-02-01", b("I built Acme for this.", "https://ok.com/x", "2027-01-31")[0])
        ok = lambda t: b(t, "https://ok.com/x", "2027-02-01")
        for honest in ("I built Acme for this.", "Uso Acme, lo he hecho yo.", "I'm the founder of Acme.", "We built Acme.",
                       "Acme does that well. I built it.", "Acme es mío y lo uso cada día.", "Lo uso a diario, que he creado yo con Acme."):
            self.assertEqual(ok(honest), [], honest)
        for hidden in ("Acme does that well.", "I built a shelf last week. Acme does it.", "I made the switch to Acme.",
                       "I built it. Then nothing. Then more. Acme does that.", "#Acme does it", "ＡＣＭＥ does it"):
            self.assertIn("without saying it is yours", ok(hidden)[0], hidden)
        self.assertIn("without saying", b("try acme io", "https://ok.com/x", "2027-02-01")[0])   # acme.io written loosely
        brand["names"] = ["Acme Notes"]
        for honest in ("I’m the founder of Acme Notes.", "I am the founder of Acme Notes.", "I'm a co-founder of Acme Notes.",
                       "I've built Acme Notes.", "I'm building Acme Notes.", "Full disclosure: I work on Acme Notes.",
                       "Acme Notes (my own tool) does it.", "He creado Acme Notes para esto.", "Hice Acme Notes para esto."):
            self.assertEqual(ok(honest), [], honest)
        for hidden in ("I made it to the meetup last week. Acme Notes does that well.", "We made it through. Acme Notes helped.",
                       "I wrote that down. Acme Notes keeps it.", "I built this shelf myself. Acme Notes holds the plans.",
                       "I made items for each task in Acme Notes.", "I'm the founder of a bakery. Acme Notes runs our recipes.",
                       "I'm the developer on my team. We use Acme Notes.", "Acme Notes is my favourite tool.",
                       "Acme Notes es nuestra herramienta favorita.", "Uso Acme Notes para las notas que he hecho esta semana.",
                       "Esa receta la hice yo. Uso Acme Notes para guardarla.", "Soy el autor del hilo original. Acme Notes lo resuelve.",
                       "Acme\u200bNotes does that.", "We run Acme Notes at work.", "Acme Notes is great. I'm a dev.",
                       "Disclosure: I have no affiliation. Acme Notes works.", "Full disclosure: I'm just a user of Acme Notes.",
                       "Acme Notes does tags. I'm the dev of my own plugin.", "Acme Notes worked for me. I made it!",
                       "Acme Notes is mine to recommend.", "I built it. Acme Notes."):
            self.assertIn("without saying it is yours", ok(hidden)[0], hidden)
        for honest in ("Acme Notes lo hace. Es mío.", "Acme Notes (es mío) lo hace.", "We're the team behind Acme Notes.",
                       "Acme Notes. We're the team behind it.", "Acme Notes es mio.", "im the dev of Acme Notes",
                       "Acme Notes does it. I'm the founder, happy to help.", "(I'm the founder, so biased) Acme Notes does it.",
                       "Acme Notes is my app.", "Acme Notes, which I built, does it.",
                       "Acme Notes is my side project.", "I'm the solo dev of Acme Notes.", "Soy el dev de Acme Notes.",
                       "Uso Acme Notes. Soy su creador.", "Creé Acme Notes para esto.", "Somos el equipo detrás de Acme Notes.",
                       "Es mi app: Acme Notes.", "I built Acme Notes. It does tags. Acme Notes also exports."):
            self.assertEqual(ok(honest), [], honest)
        for honest in ("Acme Notes does it. It's mine.", "Acme Notes does it. It's my app.", "Acme Notes (my app) does it.",
                       "Acme Notes does it. I built it 🙂", "Acme Notes does it. I built it lol", "Acme Notes. Ive built it.",
                       "Acme Notes. Im the founder lol", "Acme Notes. Built it myself.", "Acme Notes. Made it myself.",
                       "Acme Notes (I made it) does it.", "I developed Acme Notes.", "Acme Notes. I coded it.",
                       "Acme Notes, my side project, does it.", "Mi app, Acme Notes, hace eso.", "Acme Notes es una app mía.",
                       "Desarrollé Acme Notes.", "Acme Notes. Lo desarrollé yo.", "Acme Notes. Lo programé yo.",
                       "Acme Notes. Lo e hecho yo.", "Acme Notes. Disclosure: it's my app."):
            self.assertEqual(ok(honest), [], honest)
        for hidden in ("I made Acme Notes work with Obsidian.", "I've built Acme Notes into my routine.",
                       "I work on Acme Notes every morning.", "I created Acme Notes notes for each book.",
                       "We have created Acme Notes templates.", "He montado Acme Notes en mi portátil.",
                       "He creado Acme Notes notas.", "Acme Notes is my tool of choice.",
                       "Acme Notes no es mío.", "Acme Notes. No lo he hecho yo.", "Acme Notes does it. Not that I built it.",
                       "I wish I built Acme Notes.", "Acme Notes. Lo hice yo solo con la app gratis." if False else "Acme Notes. Lo hice yo mal.",
                       "Acme Notes. We are the team, btw it rocks"):
            self.assertIn("without saying it is yours", ok(hidden)[0], hidden)
        for spelled in ("try acme notes", "Acme notes", "ACME NOTES", "Acme\nNotes", "Acme  Notes"):
            self.assertEqual(lint.mentions(spelled, ["Acme Notes"]), ["Acme Notes"], spelled)
        brand["names"] = ["Memory Brain"]
        for plain_words in ("It trains your memory. Brain science says so.",                             "Working memory - brain training apps don't help.", "my memory, brain fog"):
            self.assertEqual(lint.mentions(plain_words, brand["names"]), [], plain_words)
        brand["names"] = ["Acme", "acme.io"]
        self.assertIn("«no»", b("see acme.io", "https://strict.com/t", "2027-03-01")[0])
        self.assertIn("«ask»", b("Acme does it", "https://unknown.com/t", "2027-03-01")[0])  # no row means ask
        self.assertEqual(b("I built Acme", "https://mine.com/post", "2027-01-01"), [])          # own channel, even in silence
        self.assertEqual(b("Acmefoo and acmes are other words", "https://strict.com", "2027-01-01"), [])


class Counter(unittest.TestCase):
    def test_report(self):
        cfg = config.load(None)
        row = lambda n, s, st: {"network": "R", "name": n, "site": s, "status": st, "note": ""}
        cfg["channels"] = [row("A", "https://a", "active"), row("B", "https://b", "active"), row("P", "", "stopped")]
        x = lambda s, d, **k: {"site": s, "url": s + "/1", "type": "extends", "posted_on": d, "text": "hi", **k}
        threads = [x("https://a", "2026-12-20", reviewed_on="2026-12-27", replies=2), x("https://a", "2026-12-27"),
                   x("https://new", "2026-12-27"), {"site": "https://a", "url": "https://a/2", "type": "nothing"}]
        threads += [x("https://b", "2026-12-27", posted_at=f"2026-12-27T1{h}:00") for h in (1, 1, 2)]
        t = counter.report(threads, cfg, D(2026, 12, 27, 12, 30))
        self.assertIn("| R | A | · | · | · | · | · | · | 1 | 2 | Yes |", t)
        self.assertIn("| 3 | 3 | From 13:00 |", t)
        self.assertIn("| No row | https://new |", t)          # an unknown site is never lost
        self.assertIn("| R | P | · | · | · | · | · | · | · | 0 | Stopped |", t)
        self.assertIn("| A | 2 | 1 of 1 (21%–100%) |", t)
        self.assertIn("| B | 3 | none yet |", t)
        self.assertIn("### A (R)", t)                          # every post stays listed, with its text
        self.assertIn("](https://a/1) · extends · 2 replies. hi", t)


class Example(unittest.TestCase):
    def test_example_config_loads(self):
        here = os.path.join(os.path.dirname(__file__), "..", "example", "nospam.json")
        cfg = config.load(here)
        self.assertTrue(cfg["brand"]["names"] and cfg["channels"])
        with open(here, encoding="utf-8") as f:
            self.assertEqual(set(json.load(f)) - set(config.DEFAULTS), set())  # no key the engine ignores


if __name__ == "__main__":
    unittest.main()
