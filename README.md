# Kalender von Craftkai: Website und Daten

Website https://calendar.craftkai.com/ mit zwei Kalendern, auf Deutsch, Englisch und Japanisch:

- Handwerk, Volksfeste und Feuerwerke in Japan (Daten in `data/`)
- Japan in Deutschland: https://calendar.craftkai.com/deutschland/ (Daten in `Engelbartjp/koyomi-events`)

## Suchmaschinen und KI-Suchen

Der Kalender braucht JavaScript, viele Crawler führen das nicht aus. `shared/lesbar.py` schreibt deshalb alle Termine zusätzlich als HTML:

- unsichtbar für Besucher in `docs/index.html` und `docs/deutschland/index.html`, der Kalender ersetzt die Liste beim Start,
- als Listenseiten je Sprache, Region und Monat, zum Beispiel `/deutschland/termine/berlin/`, `/en/january/`, `/ja/kansai/`, mit strukturierten Daten (Schema.org `Event`, nur bestätigte Termine),
- dazu `sitemap.xml` und `robots.txt`.

`.github/workflows/seiten.yml` baut das täglich und nach jeder Änderung an `data/events.json` oder `shared/` neu, prüft es mit `shared/test_lesbar.py` und veröffentlicht nur bei `OK`. Von Hand starten: Actions > seiten > Run workflow.

## Ordner

| Pfad | Inhalt |
|---|---|
| `data/` | freigegebene Kalenderdaten Japan, automatisch erzeugt, nicht von Hand ändern |
| `shared/` | gemeinsame Vorlage beider Länder, Konfiguration, Karten, Bau und Tests |
| `docs/` | fertige Seiten, ausgeliefert über GitHub Pages |

## Lokal bauen und prüfen

```
python3 shared/build.py --de ../koyomi-events/data/events.json
python3 shared/test.py --de ../koyomi-events/data/events.json
python3 shared/test_lesbar.py --de ../koyomi-events/data/events.json
python3 shared/test_seiten.py --de ../koyomi-events
```

Angaben nach Veröffentlichungen der Veranstalter, ohne Gewähr. Hinweise und fehlende Termine: https://calendar.craftkai.com/melden/
