# KŌGEI-KOYOMI 工芸暦

Handwerks-Events in Japan für erlebnisorientierte Deutsche, kuratiert von Craftkai.
Keramikmärkte, offene Werkstätten, Volksfeste, große Sommerfeuerwerke, Rituale, Ausstellungen und Messen. Dreisprachig (DE/EN/JA), mit Japan-Karte. Live: https://calendar.craftkai.com/ (Japan) und https://calendar.craftkai.com/deutschland/ (Deutschland, Daten aus koyomi-events). Englisch: `?lang=en`

## Wie es zusammenspielt

```
1. und 15. jedes Monats: geplante Aufgabe (Claude)
   │  arbeitet AGENT.md ab: Quellenregister, Stammliste, Recherche auf Japanisch,
   │  pflegt data/events.json, setzt je 3 Empfehlungen für vier Wochen, prüft mit validate.py und coverage.py
   ▼
GitHub: data/events.json ──(push auf main)──► raw.githubusercontent.com
                                                   ▼
GitHub Pages: docs/index.html lädt die Daten live (Fallback: eingebettete Kopie)
```

## Suchmaschinen und KI-Suchen

Der Kalender braucht JavaScript, viele Crawler führen das nicht aus. `shared/lesbar.py` schreibt deshalb alle Termine zusätzlich als HTML:

- unsichtbar für Besucher in `docs/index.html` und `docs/deutschland/index.html`, der Kalender ersetzt die Liste beim Start,
- als Listenseiten je Sprache, Region und Monat, zum Beispiel `/deutschland/termine/berlin/`, `/en/january/`, `/ja/kansai/`, mit strukturierten Daten (Schema.org `Event`, nur bestätigte Termine),
- dazu `sitemap.xml` und `robots.txt`.

`.github/workflows/seiten.yml` baut das täglich und nach jeder Änderung an `data/events.json` oder `shared/` neu, prüft es mit `shared/test_lesbar.py` und veröffentlicht nur bei `OK`. Von Hand starten: Actions > seiten > Run workflow.

## Ordner

| Pfad | Inhalt |
|---|---|
| `AGENT.md` | Anleitung für den Agenten |
| `data/events.json` | Events, Highlights, Radar (Termin folgt), regelmäßige Märkte, feste Orte |
| `data/sources.json` | Quellenregister mit Rhythmus und letzter Prüfung |
| `data/watchlist.json` | Stammliste wiederkehrender Termine, muss in jedem Lauf aufgelöst sein |
| `data/runs/` | Protokoll jedes Laufs, inklusive Abschnitt „Für Craftkai“ |
| `data/archive/` | Abgelaufene Events |
| `scripts/validate.py` | Schema, Koordinaten, Sprachen, keine Gedankenstriche, Highlight-Regeln |
| `scripts/coverage.py` | Quellen im Rhythmus geprüft, Stammliste aufgelöst |
| `shared/` | Gemeinsame Vorlage beider Länder, Konfiguration, Karten, `build.py` und `test.py` |
| `docs/index.html`, `docs/deutschland/index.html` | Fertige Seiten mit eigenen SVG-Karten |

## GitHub Pages einschalten (einmalig)

Settings > Pages > Build and deployment: Source „Deploy from a branch“, Branch `main`, Ordner `/docs`, Save.
Die Seite ist dann unter https://engelbartjp.github.io/kogei-koyomi/ erreichbar. Einbindung in craftkai.com per Link oder iframe.

## Lokal prüfen

```
python3 scripts/validate.py --today 2026-12-15
python3 scripts/coverage.py --due --today 2026-12-15
python3 shared/build.py --de ../koyomi-events/data/events.json
python3 shared/test.py --de ../koyomi-events/data/events.json
python3 shared/test_lesbar.py --de ../koyomi-events/data/events.json
python3 -m http.server   # dann http://localhost:8000/docs/?today=2026-12-15
```
