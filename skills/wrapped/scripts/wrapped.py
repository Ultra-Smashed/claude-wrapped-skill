#!/usr/bin/env python3
"""Claude Wrapped – rechnet dein Jahr mit Claude aus und baut die Story.

Zwei Schritte:

  python3 wrapped.py analyze <export.zip|ordner|conversations.json> [--claude-code [~/.claude]]
                     [--year 2026] [--tz Europe/Berlin] [--work ./wrapped-work]
      -> wrapped-work/stats.json        alle Kennzahlen (exakt gezählt)
      -> wrapped-work/index.jsonl       ein Eintrag pro Gespräch (nur lokal, für die Themen)
      -> wrapped-work/stichprobe.md     Titel + Anfang der Gespräche für die Themen-Analyse

  python3 wrapped.py build [--work ./wrapped-work] [--out claude-wrapped-2026.html] [--card karte.png]
      liest stats.json, index.jsonl und insights.json (von Claude geschrieben),
      zählt die Themen über ALLE Gespräche aus und schreibt die Story (HTML) und die Karte (PNG).

Nur Standardbibliothek. Pillow ist optional (für die PNG-Karte).
Es wird nichts hochgeladen.
"""
from __future__ import annotations

import argparse
import base64
import collections
import datetime as dt
import io
import json
import os
import random
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"

# --------------------------------------------------------------------------- Zeit

def get_tz(name: str):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        print(f"Hinweis: Zeitzone {name!r} nicht gefunden, nehme UTC+1.", file=sys.stderr)
        return dt.timezone(dt.timedelta(hours=1))


def parse_ts(s):
    if not s:
        return None
    if isinstance(s, (int, float)):
        v = float(s)
        if v > 1e12:
            v /= 1000
        return dt.datetime.fromtimestamp(v, tz=dt.timezone.utc)
    s = str(s).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    # Mikrosekunden mit mehr als 6 Stellen kürzen
    s = re.sub(r"(\.\d{6})\d+", r"\1", s)
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d

# --------------------------------------------------------------------------- Text

WORD_RE = re.compile(r"[\wÄÖÜäöüß'’-]+", re.UNICODE)
THANKS_RE = re.compile(r"\b(danke|dankeschön|dankesehr|vielen dank|thx|thanks|thank you|thank u|merci|gracias)\b", re.I)
PLEASE_RE = re.compile(r"\b(bitte|please|pls|plz)\b", re.I)


EMOJI_ANY = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
GREET_RE = re.compile(r"^\s*(hallo|hi|hey|moin|servus|huhu|hello|guten (morgen|tag|abend)|liebe[rs]? claude|hallöchen)\b", re.I)
SIGNOFF_RE = re.compile(r"(liebe grüße|viele grüße|beste grüße|mit freundlichen grüßen|mfg|\blg\b|gruß|cheers|best regards)", re.I)
SLANG_RE = re.compile(r"\b(lol|haha+|hihi|xd|digga|krass|nice|cringe|bro|alter|geil|mega|lit|omg|wtf)\b", re.I)


def words(t: str) -> int:
    return len(WORD_RE.findall(t or ""))


def clean_line(t: str, n: int = 160) -> str:
    t = re.sub(r"\s+", " ", (t or "")).strip()
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


OPENER_SKIP = {"", "ich", "i", "the", "a", "der", "die", "das", "und", "and", "ok", "okay", "ja", "nein", "yes", "no"}


def opener(t: str):
    ws = [w.lower() for w in WORD_RE.findall(t or "")][:2]
    if len(ws) < 2 or ws[0] in OPENER_SKIP and ws[1] in OPENER_SKIP:
        return None
    if any(len(w) > 18 or w.isdigit() for w in ws):
        return None
    return " ".join(ws)

# --------------------------------------------------------------------------- Laden: claude.ai-Export

def _load_json_from(path: Path):
    """Gibt (conversations_list) aus Zip, Ordner oder Datei zurück."""
    if path.is_dir():
        cands = list(path.rglob("conversations.json"))
        if not cands:
            raise SystemExit(f"Keine conversations.json in {path} gefunden.")
        with open(cands[0], "rb") as f:
            return json.load(f)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.endswith("conversations.json")]
            if not names:
                # verschachteltes Zip?
                inner = [n for n in z.namelist() if n.lower().endswith(".zip")]
                for n in inner:
                    data = z.read(n)
                    with zipfile.ZipFile(io.BytesIO(data)) as z2:
                        nn = [m for m in z2.namelist() if m.endswith("conversations.json")]
                        if nn:
                            return json.loads(z2.read(nn[0]))
                raise SystemExit("Im Zip ist keine conversations.json. Ist das der Datenexport aus Claude?")
            return json.loads(z.read(names[0]))
    with open(path, "rb") as f:
        return json.load(f)


def _msg_text(m: dict) -> str:
    t = m.get("text")
    if isinstance(t, str) and t.strip():
        return t
    parts = []
    for c in m.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "text" and isinstance(c.get("text"), str):
            parts.append(c["text"])
    return "\n".join(parts)


def load_claude_ai(path: Path):
    data = _load_json_from(path)
    if isinstance(data, dict):
        data = data.get("conversations") or data.get("data") or []
    convs = []
    for c in data:
        if not isinstance(c, dict):
            continue
        msgs = []
        for m in c.get("chat_messages") or c.get("messages") or []:
            sender = (m.get("sender") or m.get("role") or "").lower()
            role = "user" if sender in ("human", "user") else "assistant" if sender in ("assistant", "claude") else None
            if not role:
                continue
            ts = parse_ts(m.get("created_at") or m.get("updated_at")) or parse_ts(c.get("created_at"))
            if ts is None:
                continue
            nfiles = len(m.get("attachments") or []) + len(m.get("files") or [])
            msgs.append({"role": role, "ts": ts, "text": _msg_text(m), "files": nfiles})
        if not msgs:
            continue
        msgs.sort(key=lambda x: x["ts"])
        convs.append({
            "id": c.get("uuid") or c.get("id") or str(len(convs)),
            "title": (c.get("name") or "").strip(),
            "summary": (c.get("summary") or "").strip(),
            "source": "claude.ai",
            "project": None,
            "msgs": msgs,
            "tools": 0,
        })
    return convs

# --------------------------------------------------------------------------- Laden: Claude Code (~/.claude)

SKIP_PREFIX = ("<command-", "<local-command", "Caveat:", "<system-reminder", "[Request interrupted")


def load_claude_code(root: Path):
    proj_dir = root / "projects"
    if not proj_dir.is_dir():
        print(f"Hinweis: {proj_dir} nicht gefunden – Claude Code übersprungen.", file=sys.stderr)
        return []
    convs = []
    for f in sorted(proj_dir.rglob("*.jsonl")):
        if "subagents" in f.parts:
            continue
        msgs, title, cwd, tools = [], "", None, 0
        try:
            fh = open(f, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except Exception:
                    continue
                typ = e.get("type")
                if typ == "summary" and e.get("summary"):
                    title = title or e["summary"]
                    continue
                if typ not in ("user", "assistant") or e.get("isSidechain") or e.get("isMeta"):
                    continue
                cwd = cwd or e.get("cwd")
                ts = parse_ts(e.get("timestamp"))
                if ts is None:
                    continue
                content = (e.get("message") or {}).get("content")
                if typ == "user":
                    if isinstance(content, str):
                        text = content
                    elif isinstance(content, list):
                        if any(isinstance(c, dict) and c.get("type") == "tool_result" for c in content):
                            continue
                        text = "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
                    else:
                        continue
                    if not text.strip() or text.lstrip().startswith(SKIP_PREFIX):
                        continue
                    msgs.append({"role": "user", "ts": ts, "text": text, "files": 0})
                else:
                    if isinstance(content, list):
                        tools += sum(1 for c in content if isinstance(c, dict) and c.get("type") == "tool_use")
                        text = "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
                    else:
                        text = content if isinstance(content, str) else ""
                    if text.strip():
                        msgs.append({"role": "assistant", "ts": ts, "text": text, "files": 0})
        if not any(m["role"] == "user" for m in msgs):
            continue
        msgs.sort(key=lambda x: x["ts"])
        first_user = next(m["text"] for m in msgs if m["role"] == "user")
        proj = Path(cwd).name if cwd else f.parent.name
        convs.append({
            "id": f.stem,
            "title": title or clean_line(first_user, 70),
            "summary": "",
            "source": "Claude Code",
            "project": proj,
            "msgs": msgs,
            "tools": tools,
        })
    return convs

# --------------------------------------------------------------------------- Typen

TYPES = {
    "night_deep":   {"name": "Nachtschicht-Architekt", "emoji": "🌙", "desc": "Wenn andere schlafen, baust du an den großen Dingen. Lange Gespräche, späte Stunden, viel Plan."},
    "night_quick":  {"name": "Mitternachts-Funke", "emoji": "⚡", "desc": "Spät, schnell, auf den Punkt. Deine besten Ideen kommen, wenn das Handy eigentlich weg sollte."},
    "morning_deep": {"name": "Morgen-Stratege", "emoji": "🌅", "desc": "Du denkst die großen Fragen durch, bevor der Tag richtig losgeht."},
    "morning_quick": {"name": "Frühstarter", "emoji": "☕", "desc": "Kurz gefragt, schnell erledigt – und das, bevor die anderen den ersten Kaffee haben."},
    "day_deep":     {"name": "Tiefentaucher", "emoji": "🤿", "desc": "Du gibst dich nicht mit der ersten Antwort zufrieden. Du bleibst dran, bis es wirklich sitzt."},
    "day_quick":    {"name": "Schnellschalter", "emoji": "🏓", "desc": "Viele Fragen, kurze Wege, null Leerlauf. Claude ist dein Pingpong-Partner fürs Denken."},
}


def pick_type(hours: list[int], median_prompts: float):
    total = sum(hours) or 1
    night = sum(hours[h] for h in (21, 22, 23, 0, 1, 2, 3)) / total
    morning = sum(hours[h] for h in (4, 5, 6, 7, 8, 9)) / total
    if night >= 0.30:
        band = "night"
    elif morning >= 0.25:
        band = "morning"
    else:
        band = "day"
    depth = "deep" if median_prompts >= 5 else "quick"
    key = f"{band}_{depth}"
    return {"key": key, **TYPES[key], "night_share": round(night, 3), "morning_share": round(morning, 3)}

# --------------------------------------------------------------------------- Analyse

def analyze(args):
    tz = get_tz(args.tz)
    now = dt.datetime.now(tz)
    year = int(args.year) if args.year else now.year
    convs = []
    for p in args.inputs:
        convs += load_claude_ai(Path(p).expanduser())
    if args.claude_code is not None:
        root = Path(args.claude_code or "~/.claude").expanduser()
        convs += load_claude_code(root)
    if not convs:
        raise SystemExit("Keine Gespräche gefunden.")
    # Geteilte Exporte (conversations-000.zip, -001 …) können sich überschneiden
    seen, uniq = set(), []
    for c in convs:
        key = (c["source"], c["id"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(c)
    convs = uniq

    start = dt.date(year, 1, 1)
    end = dt.date(year, 12, 31)
    period_end = min(end, now.date()) if year == now.year else end
    # Erst seit dem ersten Gespräch zählen (neue Nutzer, Exporte ab Jahresmitte)
    first_any = min(m["ts"].astimezone(tz).date() for c in convs for m in c["msgs"])
    period_start = max(start, first_any)
    ndays = (end - start).days + 1

    daily = [0] * ndays
    months = [0] * 12
    hours = [0] * 24
    weekdays = [0] * 7
    day_set = set()
    tot = collections.Counter()
    openers = collections.Counter()
    first = None
    year_convs = []
    projects = collections.Counter()
    sources = collections.Counter()
    style = collections.Counter()
    emojis = collections.Counter()
    style_pool = []

    for c in convs:
        ms = [m for m in c["msgs"] if m["ts"].astimezone(tz).date().year == year]
        if not ms:
            continue
        users = [m for m in ms if m["role"] == "user"]
        if not users:
            continue
        for m in ms:
            loc = m["ts"].astimezone(tz)
            if m["role"] == "user":
                i = (loc.date() - start).days
                daily[i] += 1
                months[loc.month - 1] += 1
                hours[loc.hour] += 1
                weekdays[loc.weekday()] += 1
                day_set.add(loc.date())
                tot["prompts"] += 1
                tot["words_user"] += words(m["text"])
                tot["files"] += m["files"]
                tot["questions"] += m["text"].count("?")
                tot["thanks"] += len(THANKS_RE.findall(m["text"]))
                tot["please"] += len(PLEASE_RE.findall(m["text"]))
                o = opener(m["text"])
                if o:
                    openers[o] += 1
                t = m["text"].strip()
                style["n"] += 1
                es = EMOJI_ANY.findall(t)
                if es:
                    style["with_emoji"] += 1
                    emojis.update(es)
                style["exclaim"] += t.count("!")
                style["dots"] += t.count("...") + t.count("…")
                if t[:1].islower():
                    style["lower_start"] += 1
                if GREET_RE.search(t):
                    style["greeting"] += 1
                if SIGNOFF_RE.search(t[-80:]):
                    style["signoff"] += 1
                style["slang"] += len(SLANG_RE.findall(t))
                style["caps_words"] += len(re.findall(r"\b[A-ZÄÖÜ]{4,}\b", t))
                if 3 <= words(t) <= 60 and "```" not in t:
                    style_pool.append((c["id"], clean_line(t, 180)))
                if first is None or m["ts"] < first["ts"]:
                    first = {"ts": m["ts"], "text": m["text"], "conv": c["title"]}
            else:
                tot["replies"] += 1
                tot["words_claude"] += words(m["text"])
        tot["tools"] += c["tools"]
        sources[c["source"]] += 1
        if c["project"]:
            projects[c["project"]] += len(users)
        fu = users[0]
        year_convs.append({
            "id": c["id"],
            "title": c["title"] or clean_line(fu["text"], 70),
            "has_title": bool(c["title"]),
            "first": clean_line(fu["text"], 300),
            "summary": clean_line(c["summary"], 300),
            "source": c["source"],
            "project": c["project"],
            "prompts": len(users),
            "messages": len(ms),
            "date": ms[0]["ts"].astimezone(tz).date().isoformat(),
            "month": ms[0]["ts"].astimezone(tz).month,
        })

    if not year_convs:
        years = sorted({m["ts"].astimezone(tz).year for c in convs for m in c["msgs"]})
        raise SystemExit(f"Keine Gespräche im Jahr {year}. Jahre im Export: {years}")

    # Serien
    best, cur, best_end = 0, 0, None
    for i in range(ndays):
        if daily[i] > 0:
            cur += 1
            if cur > best:
                best, best_end = cur, i
        else:
            cur = 0
    streak = None
    if best:
        s = start + dt.timedelta(days=best_end - best + 1)
        e = start + dt.timedelta(days=best_end)
        streak = {"len": best, "start": s.isoformat(), "end": e.isoformat()}

    peak_day_i = max(range(ndays), key=lambda i: daily[i])
    longest = max(year_convs, key=lambda x: (x["messages"], x["prompts"]))
    prompts_per = sorted(x["prompts"] for x in year_convs)
    median = prompts_per[len(prompts_per) // 2]
    typ = pick_type(hours, median)
    top_open = openers.most_common(1)

    stats = {
        "year": year,
        "tz": args.tz,
        "generated": now.isoformat(timespec="minutes"),
        "sources": dict(sources),
        "period": {"start": period_start.isoformat(), "end": period_end.isoformat(),
                   "days": (period_end - period_start).days + 1, "year_days": ndays,
                   "partial": period_end < end or period_start > start},
        "totals": {
            "conversations": len(year_convs),
            "prompts": tot["prompts"],
            "replies": tot["replies"],
            "words_user": tot["words_user"],
            "words_claude": tot["words_claude"],
            "files": tot["files"],
            "questions": tot["questions"],
            "thanks": tot["thanks"],
            "please": tot["please"],
            "tool_calls": tot["tools"],
            "active_days": len(day_set),
            "median_prompts_per_chat": median,
        },
        "streak": streak,
        "daily": daily,
        "months": months,
        "hours": hours,
        "weekdays": weekdays,
        "peak": {
            "hour": max(range(24), key=lambda h: hours[h]),
            "weekday": max(range(7), key=lambda d: weekdays[d]),
            "month": max(range(12), key=lambda m: months[m]) + 1,
            "day": {"date": (start + dt.timedelta(days=peak_day_i)).isoformat(), "n": daily[peak_day_i]},
        },
        "longest": {"title": longest["title"], "messages": longest["messages"],
                    "prompts": longest["prompts"], "date": longest["date"], "id": longest["id"]},
        "first": {"text": clean_line(first["text"], 220), "at": first["ts"].astimezone(tz).isoformat(timespec="minutes"),
                  "conv": first["conv"]} if first else None,
        "opener": {"phrase": top_open[0][0], "count": top_open[0][1]} if top_open else None,
        "projects": [{"name": n, "prompts": k} for n, k in projects.most_common(5)],
        "type": typ,
    }

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(work / "index.jsonl", "w", encoding="utf-8") as f:
        for x in year_convs:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")

    # Stichprobe für die Themen: gewichtet nach Umfang, über das Jahr verteilt
    rnd = random.Random(year)
    pool = sorted(year_convs, key=lambda x: -x["prompts"])
    top = pool[:150]
    rest = pool[150:]
    sample = top + rnd.sample(rest, min(len(rest), max(0, args.sample - len(top))))
    sample.sort(key=lambda x: x["date"])
    lines = [f"# Stichprobe: {len(sample)} von {len(year_convs)} Gesprächen ({year})",
             "Format: Nr | Datum | Nachrichten von dir | Titel — Anfang des ersten Prompts", ""]
    for i, x in enumerate(sample, 1):
        extra = f" [Projekt: {x['project']}]" if x["project"] else ""
        lines.append(f"{i} | {x['date']} | {x['prompts']} | {x['title']}{extra} — {clean_line(x['first'], 140)}")
    (work / "stichprobe.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Stil-Signale für das Chat-Alter (nur Schreibstil, keine Inhalte auswerten)
    n = max(1, style["n"])
    rnd2 = random.Random(year + 1)
    seen_c, snippets = set(), []
    for cid, txt in rnd2.sample(style_pool, len(style_pool)):
        if cid in seen_c:
            continue
        seen_c.add(cid)
        snippets.append(txt)
        if len(snippets) >= 60:
            break
    st = [f"# Schreibstil {year} ({style['n']} Nachrichten von dir)", "",
          f"- Nachrichten mit Emoji: {100*style['with_emoji']/n:.1f} %" + (f" (am häufigsten: {' '.join(e for e, _ in emojis.most_common(6))})" if emojis else ""),
          f"- Ausrufezeichen pro Nachricht: {style['exclaim']/n:.2f}",
          f"- Auslassungspunkte pro Nachricht: {style['dots']/n:.2f}",
          f"- Beginnt klein geschrieben: {100*style['lower_start']/n:.1f} %",
          f"- Mit Begrüßung (Hallo, Hi, Moin …): {100*style['greeting']/n:.1f} %",
          f"- Mit Grußformel am Ende (LG, Viele Grüße, MfG …): {100*style['signoff']/n:.1f} %",
          f"- Umgangssprache (lol, haha, krass, digga …) pro 100 Nachrichten: {100*style['slang']/n:.1f}",
          f"- Wörter in GROSSBUCHSTABEN pro 100 Nachrichten: {100*style['caps_words']/n:.1f}",
          f"- Danke: {tot['thanks']} · Bitte: {tot['please']} · Fragezeichen: {tot['questions']}",
          f"- Ø Wörter pro Nachricht: {tot['words_user']/n:.1f}",
          "", "## Kurze Nachrichten (Stichprobe, je Gespräch höchstens eine)", ""]
    st += [f"- {s}" for s in snippets]
    (work / "stil.md").write_text("\n".join(st) + "\n", encoding="utf-8")

    t = stats["totals"]
    print(f"Jahr {year} ({'bis ' + period_end.strftime('%d.%m.') if stats['period']['partial'] else 'komplett'}), Quellen: {dict(sources)}")
    print(f"Gespräche {t['conversations']} · Prompts {t['prompts']} · Antworten {t['replies']} · aktive Tage {t['active_days']}")
    print(f"Längste Serie {streak['len'] if streak else 0} Tage · Peak {stats['peak']['hour']} Uhr · Typ: {typ['name']}")
    print(f"Längstes Gespräch: {longest['title']!r} ({longest['messages']} Nachrichten)")
    print(f"Geschrieben: {work/'stats.json'}, {work/'index.jsonl'}, {work/'stichprobe.md'} ({len(sample)} Einträge), {work/'stil.md'}")

# --------------------------------------------------------------------------- Themen zählen

def count_topics(index, topics):
    """Ordnet jedes Gespräch dem Thema mit den meisten Stichwort-Treffern zu, gewichtet nach Prompts."""
    compiled = []
    for t in topics:
        kws = [k.strip().lower() for k in t.get("keywords", []) if k and k.strip()]
        pats = [re.compile(r"(?<![\wäöüß])" + re.escape(k), re.I) for k in kws]
        compiled.append(pats)
    weight = [0] * len(topics)
    count = [0] * len(topics)
    unmatched_w = 0
    total_w = 0
    for x in index:
        fields = ((x["title"] + " " + (x.get("project") or ""), 3), (x.get("summary", ""), 2), (x["first"], 1))
        scores = [sum(wt for p in pats for txt, wt in fields if txt and p.search(txt)) for pats in compiled]
        w = x["prompts"]
        total_w += w
        if scores and max(scores) > 0:
            k = scores.index(max(scores))
            weight[k] += w
            count[k] += 1
        else:
            unmatched_w += w
    out = []
    for t, w, n in zip(topics, weight, count):
        out.append({"name": t["name"], "emoji": t.get("emoji", ""), "share": w / total_w if total_w else 0,
                    "conversations": n})
    coverage = 1 - unmatched_w / total_w if total_w else 0
    return out, coverage

# --------------------------------------------------------------------------- Karte (PNG)

MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
EMOJI_RE = re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]+")


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def render_card(data: dict, out: Path):
    try:
        from PIL import Image, ImageDraw, ImageFont, ImageFilter
    except ImportError:
        print("Pillow fehlt – Karte (PNG) übersprungen.", file=sys.stderr)
        return None
    F = ASSETS / "fonts"
    serif = lambda s: ImageFont.truetype(str(F / "instrument-serif-latin-400-normal.woff2"), s)
    serif_i = lambda s: ImageFont.truetype(str(F / "instrument-serif-latin-400-italic.woff2"), s)
    sans = lambda s, w=500: ImageFont.truetype(str(F / f"instrument-sans-latin-{w}-normal.woff2"), s)
    mono = lambda s: ImageFont.truetype(str(F / "ibm-plex-mono-latin-500-normal.woff2"), s)

    W, H = 1080, 1920
    INK, CREME, LIME, GREY, DARK = "#161616", "#F6F2E8", "#E4ED82", "#D0D0D0", "#363636"
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img)

    # Hintergrund: große Ringe + Lime-Sonne
    glow = Image.new("RGB", (W, H), INK)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((560, -260, 1400, 580), fill=LIME)
    glow = glow.filter(ImageFilter.GaussianBlur(160))
    img = Image.blend(img, glow, 0.38)
    d = ImageDraw.Draw(img)
    for r, wdt in ((520, 3), (640, 2), (760, 2)):
        d.ellipse((900 - r, 120 - r, 900 + r, 120 + r), outline=DARK, width=wdt)
    d.ellipse((800, 60, 1000, 260), fill=LIME)

    def text(xy, s, font, fill, anchor="la"):
        d.text(xy, s, font=font, fill=fill, anchor=anchor)

    def fit(s, fontf, size, maxw):
        while size > 20:
            f = fontf(size)
            if d.textlength(s, font=f) <= maxw:
                return f
            size -= 4
        return fontf(size)

    year = data["year"]
    text((80, 250), f"CLAUDE WRAPPED · {year}", mono(30), LIME)
    t = data["type"]
    text((80, 400), "Mein Claude-Typ", sans(40, 500), GREY)
    name = EMOJI_RE.sub("", t["name"]).strip()
    f = fit(name, serif, 150, W - 160)
    text((80, 450), name, f, CREME)
    # Beschreibung umbrechen
    desc = EMOJI_RE.sub("", t.get("desc", "")).strip()
    fdesc = sans(36, 400)
    y = 450 + f.size + 30
    line = ""
    for wd in desc.split():
        test = (line + " " + wd).strip()
        if d.textlength(test, font=fdesc) > W - 160:
            text((80, y), line, fdesc, GREY)
            y += 50
            line = wd
        else:
            line = test
    if line:
        text((80, y), line, fdesc, GREY)
        y += 50

    # Kennzahlen-Raster
    tt = data["totals"]
    peak = data["peak"]
    cells = [
        (fmt_int(tt["conversations"]), "Gespräche"),
        (fmt_int(tt["active_days"]), "aktive Tage"),
        (f"{peak['hour']:02d}:00", "deine Stunde"),
        (f"{data['chat_age']['age']} Jahre", "Chat-Alter") if data.get("chat_age")
        else (f"{data['streak']['len'] if data.get('streak') else 0} Tage", "längste Serie"),
    ]
    y0 = max(y + 70, 880)
    cw = (W - 160 - 40) // 2
    for i, (big, small) in enumerate(cells):
        cx = 80 + (i % 2) * (cw + 40)
        cy = y0 + (i // 2) * 220
        d.line((cx, cy, cx + cw, cy), fill=DARK, width=3)
        text((cx, cy + 24), big, serif(110), LIME if i == 0 else CREME)
        text((cx, cy + 162), small.upper(), mono(26), GREY)

    # Top-Themen
    ty = y0 + 2 * 220 + 40
    topics = [x for x in data.get("topics", []) if x.get("share", 0) > 0][:3]
    if topics:
        text((80, ty), "TOP-THEMEN", mono(26), GREY)
        ty += 56
        for i, tp in enumerate(topics, 1):
            nm = EMOJI_RE.sub("", tp["name"]).strip()
            text((80, ty), f"{i}", serif_i(70), LIME)
            fn = fit(nm, lambda s: sans(s, 600), 54, W - 340)
            text((150, ty + 12), nm, fn, CREME)
            text((W - 80, ty + 18), f"{round(tp['share']*100)} %", mono(34), GREY, anchor="ra")
            ty += 88
    else:
        text((80, ty), f"Mein Monat: {MONTHS_DE[peak['month']-1]}", sans(48, 600), CREME)

    # Fuß
    d.line((80, 1700, W - 80, 1700), fill=DARK, width=2)
    text((80, 1730), "Claude Wrapped · @christopher_thanisch", mono(28), GREY)
    img.save(out, "PNG", optimize=True)
    return out

# --------------------------------------------------------------------------- Build

def build(args):
    work = Path(args.work)
    stats = json.loads((work / "stats.json").read_text(encoding="utf-8"))
    index = [json.loads(l) for l in (work / "index.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    ins_path = work / "insights.json"
    ins = json.loads(ins_path.read_text(encoding="utf-8")) if ins_path.exists() else {}
    if not ins:
        print("Hinweis: keine insights.json – Story ohne Themen und ohne persönliche Zeilen.", file=sys.stderr)

    data = dict(stats)
    topics, coverage = ([], 0.0)
    if ins.get("topics"):
        topics, coverage = count_topics(index, ins["topics"])
        topics.sort(key=lambda x: -x["share"])
    data["topics"] = topics[:5]
    data["topic_coverage"] = round(coverage, 3)

    # Typ: Name fix aus den Daten, Begründung darf Claude persönlich machen
    if ins.get("type_reason"):
        data["type"] = dict(data["type"], reason=ins["type_reason"])

    hide = set(ins.get("hide", []))
    if "first_prompt" in hide:
        data["first"] = None
    if ins.get("longest_title"):
        data["longest"] = dict(data["longest"], title=ins["longest_title"])
    if "longest_title" in hide:
        data["longest"] = dict(data["longest"], title=None)
    if ins.get("first_prompt_text") and data.get("first"):
        data["first"] = dict(data["first"], text=ins["first_prompt_text"])
    titles = ins.get("titles")
    if titles is None:
        titles = []
    data["titles"] = [clean_line(t, 60) for t in titles][:48]
    data["name"] = ins.get("name") or ""
    data["lines"] = ins.get("lines") or {}
    ca = ins.get("chat_age") or {}
    data["chat_age"] = ({"age": int(ca["age"]), "reasons": [clean_line(r, 90) for r in (ca.get("reasons") or [])][:2]}
                        if ca.get("age") else None)
    data["roast"] = [clean_line(r, 110) for r in (ins.get("roast") or [])][:3]
    data["forecast"] = [clean_line(r, 90) for r in (ins.get("forecast") or [])][:3]
    data["opener"] = None if "opener" in hide else data.get("opener")

    year = data["year"]
    out = Path(args.out or f"claude-wrapped-{year}.html")
    card = Path(args.card or out.with_name(out.stem + "-karte.png"))
    out.parent.mkdir(parents=True, exist_ok=True)

    card_uri = ""
    if render_card(data, card):
        card_uri = "data:image/png;base64," + base64.b64encode(card.read_bytes()).decode()

    tpl = (ASSETS / "story.html").read_text(encoding="utf-8")
    fonts_css = []
    for fam, file, weight, style in [
        ("Instrument Serif", "instrument-serif-latin-400-normal.woff2", 400, "normal"),
        ("Instrument Serif", "instrument-serif-latin-400-italic.woff2", 400, "italic"),
        ("Instrument Sans", "instrument-sans-latin-400-normal.woff2", 400, "normal"),
        ("Instrument Sans", "instrument-sans-latin-500-normal.woff2", 500, "normal"),
        ("Instrument Sans", "instrument-sans-latin-600-normal.woff2", 600, "normal"),
        ("Instrument Sans", "instrument-sans-latin-700-normal.woff2", 700, "normal"),
        ("IBM Plex Mono", "ibm-plex-mono-latin-400-normal.woff2", 400, "normal"),
        ("IBM Plex Mono", "ibm-plex-mono-latin-500-normal.woff2", 500, "normal"),
    ]:
        b64 = base64.b64encode((ASSETS / "fonts" / file).read_bytes()).decode()
        fonts_css.append(f"@font-face{{font-family:'{fam}';font-weight:{weight};font-style:{style};font-display:block;"
                         f"src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (tpl.replace("/*__FONTS__*/", "\n".join(fonts_css))
               .replace("__WRAPPED_DATA__", payload)
               .replace("__CARD_URI__", card_uri)
               .replace("__YEAR__", str(year)))
    out.write_text(html, encoding="utf-8")
    print(f"Story: {out} ({out.stat().st_size // 1024} KB)")
    if card_uri:
        print(f"Karte: {card}")
    if topics:
        print(f"Themen-Abdeckung: {coverage*100:.0f} % der Prompts einem Thema zugeordnet")
        for tp in topics:
            print(f"  {tp['emoji']} {tp['name']}: {tp['share']*100:.1f} % ({tp['conversations']} Gespräche)")
        if coverage < 0.6:
            print("TIPP: Abdeckung unter 60 %. Stichwörter in insights.json ergänzen und build erneut ausführen.")

# --------------------------------------------------------------------------- CLI

def main():
    ap = argparse.ArgumentParser(description="Claude Wrapped")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("inputs", nargs="*", help="claude.ai-Export (Zip, Ordner oder conversations.json)")
    a.add_argument("--claude-code", nargs="?", const="", default=None, help="Claude-Code-Verlauf einlesen (Standard ~/.claude)")
    a.add_argument("--year", default=None)
    a.add_argument("--tz", default="Europe/Berlin")
    a.add_argument("--work", default="wrapped-work")
    a.add_argument("--sample", type=int, default=400)
    b = sub.add_parser("build")
    b.add_argument("--work", default="wrapped-work")
    b.add_argument("--out", default=None)
    b.add_argument("--card", default=None)
    args = ap.parse_args()
    if args.cmd == "analyze":
        if not args.inputs and args.claude_code is None:
            ap.error("Export-Datei angeben oder --claude-code setzen.")
        analyze(args)
    else:
        build(args)


if __name__ == "__main__":
    main()
