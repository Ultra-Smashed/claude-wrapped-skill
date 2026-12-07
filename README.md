# Claude Wrapped

Dein Jahr mit Claude als Story wie bei Spotify Wrapped: 13 animierte Folien im Hochformat zum Durchtippen und am Ende eine Karte für deine Instagram-Story. Kostenlos, MIT-Lizenz.

| Folie | Was du siehst |
| --- | --- |
| **Gespräche** | Wie viele Gespräche, Nachrichten und Wörter, mit deinen echten Chat-Titeln im Laufband |
| **Chat-Alter** | Wie alt du laut deinem Schreibstil wirkst, mit zwei Indizien |
| **Tage** | Kalender mit jedem Tag, an dem du Claude genutzt hast, und deine längste Serie |
| **Monat** | Dein stärkster Monat und dein Rekordtag |
| **Uhrzeit** | Deine Stunde auf einer 24-Stunden-Uhr und dein Lieblingstag |
| **Top-Themen** | Worüber ihr am meisten geredet habt, mit Anteilen |
| **Marathon** | Dein längstes Gespräch |
| **Claude roastet dich** | Drei liebevolle Sprüche über deine Gewohnheiten |
| **Sprache** | Wie oft du Danke und Bitte gesagt hast, und dein Lieblings-Satzanfang |
| **Dein Claude-Typ** | Einer von sechs Typen, vom Nachtschicht-Architekten bis zum Schnellschalter |
| **Prognose** | Drei Vorhersagen für dein nächstes Jahr mit Claude |
| **Zusammenfassung** | Alles auf einen Blick, plus Karte zum Speichern |

Nutzt du Claude Code, kommt eine Folie mit deinen Projekten dazu.

## Installation

Der Skill heißt in Claude einfach **wrapped** (Skill-Namen dürfen „claude“ nicht enthalten).

### Claude-App (Web, Desktop)

Am schnellsten: den Link in einen neuen Chat einfügen und Claude bitten, den Skill zu installieren:

```
https://github.com/Ultra-Smashed/claude-wrapped-skill

Installier diesen Skill für mich.
```

Oder von Hand:

1. [`wrapped.zip`](https://github.com/Ultra-Smashed/claude-wrapped-skill/raw/main/wrapped.zip) herunterladen (nicht entpacken).
2. In Claude unter **Settings → Capabilities** den Schalter **Code execution and file creation** einschalten. In der neueren Ansicht heißt er **Create and edit files**.
3. **Customize → Skills** öffnen, auf **+** klicken, dann **Create skill → Upload a skill** und die ZIP-Datei wählen.

Die Menünamen stehen hier so, wie Anthropic sie in der Hilfe nennt. In der deutschen Oberfläche können sie übersetzt sein.

### Claude Code

Als Plugin:

```
/plugin marketplace add Ultra-Smashed/claude-wrapped-skill
/plugin install wrapped@wrapped
```

Oder den Ordner kopieren:

```bash
git clone https://github.com/Ultra-Smashed/claude-wrapped-skill.git
cp -r claude-wrapped-skill/skills/wrapped ~/.claude/skills/
```

## Benutzen

**In der Claude-App:**

1. Im Browser oder in der Desktop-App [claude.ai/settings/data-privacy-controls](https://claude.ai/settings/data-privacy-controls) öffnen (Einstellungen → Datenschutz) und auf **Daten exportieren** klicken. In der Handy-App gibt es den Knopf nicht. In Team- und Enterprise-Konten muss ein Owner den Export erst freischalten.
2. Auf die Mail von Anthropic warten und das Zip herunterladen (der Link gilt 24 Stunden).
3. Das Zip in einen neuen Chat ziehen und schreiben:

> Mach mein Claude Wrapped.

Ist das Zip zu groß zum Hochladen: entpacken und nur `conversations.json` hochladen.

**In Claude Code:**

> Mach mein Claude Wrapped.

Claude liest dann deinen lokalen Verlauf in `~/.claude`. Hast du zusätzlich den Export aus der App, gib den Pfad zum Zip mit an. Dann landet beides in einer Story.

**Bedienung der Story:** rechts tippen = weiter, links = zurück, gedrückt halten = Pause. Am Rechner gehen auch die Pfeiltasten und die Leertaste.

## Hinweise

**Deine Daten bleiben bei dir.** Das Script rechnet in Claudes Umgebung, lädt nichts hoch und ruft keine Website auf. Die Karte zum Teilen zeigt nur deinen Typ, Kennzahlen und Themen-Namen, keine Chat-Inhalte. Heikle Chat-Titel lässt Claude in der Story weg.

**Exakte Zahlen.** Alles Zählbare rechnet ein Python-Script aus deinem Export aus, nichts wird geschätzt. Die Themen ordnet Claude per Stichwörtern über alle Gespräche zu.

**Claude Code vergisst.** Lokale Verläufe löscht Claude Code standardmäßig nach 30 Tagen. Mit `"cleanupPeriodDays": 400` in `~/.claude/settings.json` hast du nächstes Jahr ein vollständiges Wrapped. Gelöschtes kommt dadurch nicht zurück.

**Nicht von Anthropic.** Claude Wrapped ist ein unabhängiges Projekt. Anthropics eigene Monatsübersicht findest du in Claude unter Settings → Wellbeing → Reflect.

## Dateien

```
skills/wrapped/SKILL.md            Ablauf für Claude
skills/wrapped/scripts/wrapped.py  Auswertung (analyze) und Bau der Story (build)
skills/wrapped/assets/story.html   Vorlage der Story
skills/wrapped/assets/fonts/       Schriften (SIL Open Font License)
wrapped.zip                        der Skill-Ordner als ZIP für die Claude-App
.claude-plugin/                            plugin.json, marketplace.json
```

Nach einer Änderung im Skill-Ordner die ZIP neu bauen: `cd skills && zip -r ../wrapped.zip wrapped`.

Anleitung: [thanisch.co/wissen/guides/claude-wrapped-skill](https://thanisch.co/wissen/guides/claude-wrapped-skill)

MIT-Lizenz, siehe [LICENSE](LICENSE). Schriften: Instrument Serif, Instrument Sans und IBM Plex Mono unter der SIL Open Font License. Von [Christopher Thanisch](https://thanisch.co).
