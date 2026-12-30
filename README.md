# How I tell my story

**Talk about what you build in communities, forums and groups only when you have something of your own to add, at a
pace no moderator flags, and without naming your product where the rules say no.** It is a small, zero-dependency
Python gate you run before you draft a reply: it says DRAFT or QUIET, keeps the quiet ones too, and blocks the next
post on a site that is already at its limit or already warned you. The story has to be yours: something you measured
or something you do. With neither, the answer is silence.

![python](https://img.shields.io/badge/python-3.10%2B%20·%20stdlib%20only-blue)
![license](https://img.shields.io/badge/license-MIT-green)

**What it did for one founder from December 24 to 30, 2026** (forums, Facebook groups, Telegram, Discord, LinkedIn):

- 236 threads evaluated, 53 of them answered with silence: nothing measured or practised to add, or already said.
- 204 posts, 44 reviewed a week later, 43 of those with a reply. One moderator warning, and that site stopped itself
  until it was reopened by hand.
- The brand check came later. Run over those 204 posts, it found 6 that named the product, most of them answers to
  someone who asked for the link. It now shows each one before it goes out, so naming the product is a decision.

## Why

Distribution advice says "add value first" and leaves the counting to you. The way founders get banned is not one bad
post: it is the tenth reply of the day in the same group, the same text pasted in two places, a product link in a
group whose rules forbid it, or a confident claim backed by nothing. Every one of those is checkable before you post,
so this checks them, and leaves to you what a machine cannot judge (whether the reply is any good: read it aloud).

## What it checks

| Check | Rule | Why |
|---|---|---|
| Evidence | M measured or E practised gets to answer; D reasoning only nuances, as a hypothesis; F a public source only refutes; N nothing means quiet | An answer you cannot back is the one that gets challenged |
| Freshness | Evidence older than 30 days is re-checked and re-dated before use | Old numbers get quoted as if they were today's |
| Value | Novelty and usefulness 0-2: a 0 in either, or no 2 in both, means quiet | "Already said" and "only shows you off" are the two ways a reply reads as promotion |
| Once per thread | A second post in the same thread, or re-running a QUIET until it passes, is refused | Without it the gate is a suggestion |
| Pace | 3 posts you start per site every 2 hours, 10 a day; sites under one prefix (Telegram groups) count together | Bursts are what moderators and spam filters see |
| Replies | A reply to whoever answered you (`…/reply-name`) spends no limit | Answering people back is the conversation, not promotion |
| Warnings | A site that warned or deleted stops until you reopen it by hand | One warning is cheap; a second is a ban |
| Review | Posts older than 7 days must be reviewed before new threads; after 20 reviewed with fewer than 3 replies, STOP | Volume with no replies is noise |
| Form | One number at most, no report phrases ("small sample"), no three short sentences in a row, no "On X:" openings | Chained numbers and hedges read as a generated report |
| Brand | Your product's names are blocked in communities before `silent_until`, and on sites whose rules say `no` or `ask`; your own channels (`always`) are never blocked | A new account that names its product from day one is spam, whatever the reply says |
| Duplicates | The same text posted twice is flagged | Copy-paste across groups is the first thing reported |

The manual part (directories, cold email, personal profiles) is in [docs/manual-checklist.md](docs/manual-checklist.md).

## Quick start

```bash
git clone https://github.com/csmoya/how-i-tell-my-story && cd how-i-tell-my-story
cp example/nospam.json .   # your brand, sites and channels go here; the engine holds none of it
python3 -m nospam evaluate --site https://www.facebook.com/groups/111 --url https://www.facebook.com/groups/111/posts/9 \
  --type answers --evidence E --evidence-date 2026-12-28 --novelty 1 --usefulness 2 --reason "asks how to find old notes; I search by tag every week"
python3 -m nospam lint --site https://www.facebook.com/groups/111 --text "your draft"
python3 -m nospam posted --url https://www.facebook.com/groups/111/posts/9 --text "what actually went out"
python3 -m nospam counter     # posts per channel per day, and which ones can take another now
```

`python3 -m nospam --help` lists every command. With an agent (Claude Code, Codex), point it at this README and have it
run `evaluate` before it drafts anything and `lint` before it shows you the draft. The agent never posts: you do.

## Config

Everything that is yours lives in `nospam.json`: `limits`, `families`, `brand` (`names`, `silent_until`, and per-site
`always`/`yes`/`ask`/`no`, matched by prefix; a site with no row counts as `ask`), `lint`, `channels` and where to write the
counter. See [example/nospam.json](example/nospam.json).

## Tests

```bash
python3 -m unittest discover -s tests
git config core.hooksPath .githooks   # the same tests run before every push; there is no CI
```

MIT. By Carlos Moya, who also wrote [how-i-build-with-ai](https://github.com/csmoya/how-i-build-with-ai) and
[stay-cited-by-ai-search](https://github.com/csmoya/stay-cited-by-ai-search).
