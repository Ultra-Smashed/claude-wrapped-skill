---
name: wrapped
description: "Claude Wrapped: dein Jahr mit Claude als animierte 9:16-Story im Stil von Spotify Wrapped, mit Karte zum Teilen. Liest den Datenexport aus der Claude-App (Zip oder conversations.json) und/oder den Claude-Code-Verlauf (~/.claude) und zählt exakt: Gespräche, Nachrichten, Wörter, aktive Tage, längste Serie, Monat, Uhrzeit, längstes Gespräch, erster Prompt, Danke/Bitte, Top-Themen und dein Claude-Typ. Benutze diesen Skill immer, wenn jemand Claude Wrapped, Jahresrückblick, Jahresrückblick mit Claude, „mein Jahr mit Claude“, Wrapped, Year in Review, Statistik oder Auswertung der eigenen Chats, „wie oft nutze ich Claude“ erwähnt oder einen Claude-Datenexport (data-…zip, conversations.json) hochlädt."
---

# Claude Wrapped

Macht aus dem eigenen Claude-Verlauf eine Story zum Durchtippen (12 Folien, 9:16, Animationen) und eine Karte als PNG für die Instagram-Story. Alles Zählbare rechnet `scripts/wrapped.py` exakt aus. Du (Claude) übernimmst nur, was Urteil braucht: Themen, Auswahl der Titel, kurze Sprüche, Datenschutz-Check.

## Ablauf

### 1. Daten finden

**Claude-App (Web, Desktop):** Liegt ein Export im Chat (`data-….zip`, ein Ordner oder `conversations.json`), nimm ihn. Fehlt er, erkläre in drei kurzen Schritten, wie man ihn bekommt, und hör dann auf:

1. Im Browser oder in der Desktop-App (nicht in der Handy-App) **claude.ai/settings/data-privacy-controls** öffnen, also Einstellungen → Datenschutz (englisch: Settings → Privacy), und auf **Daten exportieren / Export data** klicken.
2. Die Mail von Anthropic abwarten (kann ein paar Minuten bis Stunden dauern) und das Zip herunterladen. Der Link gilt 24 Stunden.
3. Das Zip hier in den Chat ziehen und „Mach mein Claude Wrapped“ schreiben. Ist das Zip zu groß zum Hochladen: entpacken und nur `conversations.json` hochladen. Große Exporte kommen in mehreren Teilen (`conversations-000.zip`, `-001.zip` …): alle hochladen, `analyze` nimmt mehrere Dateien auf einmal.

Fehlt der Knopf: In der Handy-App gibt es ihn nicht. In Team- und Enterprise-Konten muss ein Owner den Export für Mitglieder freischalten; der Primary Owner exportiert über Organisationseinstellungen → Daten und Datenschutz. Ohne Export geht es dann nur mit Claude Code (`~/.claude`).

**Claude Code:** Gibt es `~/.claude/projects`, nimm `--claude-code` dazu. Hat die Person auch einen Export aus der App, beides zusammen einlesen. Hinweis, falls die Zahlen klein wirken: Claude Code löscht lokale Verläufe standardmäßig nach 30 Tagen. Mit `"cleanupPeriodDays": 400` in `~/.claude/settings.json` bleibt fürs nächste Jahr alles erhalten.

### 2. Auswerten

```bash
python3 <skill>/scripts/wrapped.py analyze <export.zip> [--claude-code] --year <Jahr> --tz <Zeitzone> --work wrapped-work
```

- `<skill>` ist der Ordner dieser SKILL.md.
- Jahr: das aktuelle, außer die Person nennt ein anderes.
- Zeitzone: die der Person, wenn bekannt, sonst `Europe/Berlin`.
- Ergebnis: `wrapped-work/stats.json` (alle Zahlen, inklusive Claude-Typ), `index.jsonl` (ein Eintrag pro Gespräch) und `stichprobe.md` (bis zu 400 Gespräche: Titel und Anfang des ersten Prompts).

Prüf in der Ausgabe den Zeitraum: Beginnt er deutlich nach dem 1. Januar und heißt die Datei `…-000.zip`, fehlen vermutlich weitere Teile des Exports. Bau trotzdem und sag in einem Satz dazu, dass die Story mit allen Teilen vollständig wird.

Lies `stichprobe.md` vollständig und `stats.json` (ohne die langen Arrays `daily`, `hours`, `months`, `weekdays`).

### 3. insights.json schreiben

Schreib `wrapped-work/insights.json`. Alle Felder sind optional, aber `topics` macht die Story erst persönlich:

```json
{
  "name": "Chris",
  "topics": [
    {"name": "Reels & Scripts", "emoji": "🎬", "keywords": ["reel", "script", "hook", "caption", "storyboard"]},
    {"name": "Code & Website", "emoji": "💻", "keywords": ["bug", "next.js", "supabase", "python", "fehler"]}
  ],
  "titles": ["Hook-Ideen für das Wrapped-Reel", "Rezept Kürbissuppe", "…"],
  "type_reason": "Fast 40 % deiner Nachrichten kamen nach 21 Uhr – meistens zu Reels.",
  "first_prompt_text": null,
  "longest_title": null,
  "hide": [],
  "lines": {
    "gespraeche": "…", "woerter": "…", "tage": "…", "monat": "…", "uhrzeit": "…",
    "themen": "…", "marathon": "…", "erster": "…", "sprache": "…", "projekte": "…"
  }
}
```

- **name:** Vorname, nur wenn du ihn sicher kennst (aus dem Gespräch oder dem Profil). Sonst weglassen.
- **topics:** 5–7 Themen, die zusammen den Großteil der Stichprobe abdecken. Name kurz (höchstens 22 Zeichen), ein passendes Emoji, 5–15 Stichwörter in den Sprachen, in denen die Person schreibt. Stichwörter sind Wortanfänge, die in Titeln oder ersten Prompts vorkommen (`"rezept"` trifft auch „Rezepte“). Keine Allerweltswörter wie „hilfe“, „text“, „frage“. Das Script ordnet damit **alle** Gespräche zu und rechnet die Anteile aus. Du schätzt keine Prozente.
- **titles:** 30–40 echte Chat-Titel aus der Stichprobe für das Laufband auf Folie 2. Bunt gemischt und gern lustig, aber nur harmlose (siehe Datenschutz).
- **type_reason:** ein Satz, warum der Typ passt, mit einer echten Zahl aus `stats.json`. Den Typ selbst legt das Script fest; ändere ihn nicht.
- **lines:** kurze Sprüche wie bei Spotify, je höchstens 55 Zeichen, nur für 3–5 Folien, wo dir wirklich etwas Gutes einfällt. Warm und witzig, nie wertend („Du solltest weniger …“ ist tabu), nichts zu Gesundheit, Schlaf oder Gewicht.
- **first_prompt_text / longest_title:** nur setzen, wenn das Original heikel ist. Dann eine neutrale Umschreibung („Eine Frage zu deiner Website“) oder `hide` nutzen.
- **hide:** mögliche Werte `"first_prompt"`, `"longest_title"`, `"opener"`.

### 4. Bauen

```bash
python3 <skill>/scripts/wrapped.py build --work wrapped-work --out <Ausgabeordner>/claude-wrapped-<Jahr>.html
```

Das Script meldet die **Themen-Abdeckung**. Liegt sie unter 60 %, ergänze Stichwörter (oder ein Thema) und baue noch einmal. Höchstens zwei Runden.

Ausgabeordner:

- **Claude-App:** `/mnt/user-data/outputs/`. Beide Dateien (HTML und `-karte.png`) an die Person geben.
- **Claude Code:** `~/claude-wrapped/`, danach die HTML-Datei öffnen (`open` auf dem Mac, sonst `xdg-open`).

### 5. Übergeben

Kurz und mit Vorfreude, ohne die Story vorwegzunehmen: ein Satz, was drin ist, dann der Hinweis zur Bedienung. **Den Claude-Typ nicht verraten**, der ist die Pointe der Story.

> Dein Claude Wrapped 2026 ist fertig: 12 Folien, die du durchtippen kannst. Rechts tippen = weiter, links = zurück, gedrückt halten = Pause. Die Karte für deine Instagram-Story liegt als PNG daneben.

Danach anbieten: Themen anpassen, Sprüche ändern, ein anderes Jahr.

## Datenschutz (immer)

1. **Nichts verlässt die Umgebung.** Das Script rechnet lokal, lädt nichts hoch und ruft keine Website auf. Schick keine Inhalte aus dem Export an Tools, Konnektoren oder die Websuche.
2. **Keine heiklen Inhalte in Story oder Karte.** Titel, Sprüche, erster Prompt und Marathon-Titel dürfen nichts zeigen zu Gesundheit, Psyche, Sex, Finanzen/Schulden, Recht/Konflikten, Beziehungskrisen oder Dritten mit Namen. Im Zweifel weglassen oder neutral umschreiben. Themen-Namen ebenso neutral halten (lieber „Gesundheit“ als die Diagnose).
3. **Die Karte (PNG) zeigt nie Chat-Inhalte,** nur Typ, Kennzahlen und Themen-Namen. Das ist im Script so gebaut.
4. **Nicht nacherzählen.** Im Chat keine Gesprächsinhalte zitieren außer dem, was in der Story steht.

## Wenn etwas nicht passt

- **„Keine Gespräche im Jahr …“:** Das Script nennt die Jahre im Export. Nachfragen, welches gemeint ist, oder das letzte volle nehmen.
- **Sehr wenige Gespräche (unter 20):** Trotzdem bauen und ehrlich dazusagen, dass die Story mit mehr Verlauf spannender wird.
- **Pillow fehlt:** Die Story funktioniert trotzdem, nur ohne PNG-Karte. `pip install pillow` versuchen.
- **Story auf dem Handy aufnehmen oder fürs Video zeigen:** `claude-wrapped-<Jahr>.html?clean=1` blendet die Fortschrittsbalken und Knöpfe aus, `?slide=5` springt zu Folie 5, `?autoplay=0` stoppt das automatische Weiterblättern.

## Dateien

| Datei | Inhalt |
|---|---|
| `scripts/wrapped.py` | `analyze` (Export und Claude Code lesen, zählen, Typ, Stichprobe) und `build` (Themen zählen, Story und Karte bauen). Nur Standardbibliothek, Pillow optional. |
| `assets/story.html` | Vorlage der Story. Schriften (Instrument Serif, Instrument Sans, IBM Plex Mono, OFL) bettet `build` ein, die Datei funktioniert offline. |
| `assets/fonts/` | Schriften und ihre Lizenzen. |

Die sechs Claude-Typen (aus Hauptuhrzeit und Länge der Gespräche): Nachtschicht-Architekt 🌙, Mitternachts-Funke ⚡, Morgen-Stratege 🌅, Frühstarter ☕, Tiefentaucher 🤿, Schnellschalter 🏓.
