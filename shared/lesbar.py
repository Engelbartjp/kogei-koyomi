"""Lesbare Fassung beider Kalender für Suchmaschinen und KI-Suchen. Wird von shared/build.py aufgerufen, keine Fremdpakete.

Was entsteht:
- block():  alle Termine als schlichte Liste im HTML von docs/index.html und docs/deutschland/index.html.
            Im Browser ist die Liste unsichtbar (Klasse „js“ im Kopf) und wird beim Start vom Kalender ersetzt.
- pages():  Listenseiten in drei Sprachen: Übersicht, je Region, je Monat. Dazu sitemap.xml und robots.txt.

Die Monatsseiten haben feste Adressen ohne Jahr (termine/januar/) und zeigen immer den nächsten Januar.
Abgelaufene Termine fallen beim nächsten Bau heraus. Den Bau startet .github/workflows/seiten.yml.
"""
import datetime as dt, html, json, pathlib, re

U = "https://calendar.craftkai.com/"
LANGS = ("de", "en", "ja"); LI = {"de": 0, "en": 1, "ja": 2}
MIN = 3   # weniger Termine: Seite bleibt erreichbar, steht aber nicht in der Sitemap und bittet um noindex
MON = (["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"],
       ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"])
MSLUG = {"de": ["januar", "februar", "maerz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"], "en": [m.lower() for m in MON[1]]}
MSLUG["ja"] = MSLUG["en"]
WD = (["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], ["月", "火", "水", "木", "金", "土", "日"])
ROOTS = {("jp", "de"): "termine/", ("de", "de"): "deutschland/termine/", ("jp", "en"): "en/", ("de", "en"): "en/germany/", ("jp", "ja"): "ja/", ("de", "ja"): "ja/germany/"}
APP = {"jp": "", "de": "deutschland/"}

# Wo? je Region, so wie Menschen suchen. Fehlt eine Region hier, wird der Name aus der Konfiguration genommen.
WO = {
    "berlin": ("in Berlin", "in Berlin", "ベルリン"), "hamburg": ("in Hamburg", "in Hamburg", "ハンブルク"), "muenchen": ("in München", "in Munich", "ミュンヘン"),
    "rheinruhr": ("in Düsseldorf, Köln und an Rhein und Ruhr", "in Düsseldorf, Cologne and Rhine-Ruhr", "デュッセルドルフ・ケルン（ライン＝ルール）"),
    "rheinmain": ("in Frankfurt und Rhein-Main", "in Frankfurt and Rhine-Main", "フランクフルト（ライン＝マイン）"),
    "dresden-leipzig": ("in Dresden und Leipzig", "in Dresden and Leipzig", "ドレスデン・ライプツィヒ"),
    "kansai": ("in Kyoto, Osaka und Kansai", "in Kyoto, Osaka and Kansai", "京都・大阪（関西）"), "kanto": ("in Tokyo und Kanto", "in Tokyo and Kanto", "東京（関東）"),
    "kyushu": ("auf Kyushu", "in Kyushu", "九州"), "hokuriku": ("in Kanazawa und Hokuriku", "in Kanazawa and Hokuriku", "金沢（北陸）"),
    "chubu": ("in Nagoya, Gifu und Chubu", "in Nagoya, Gifu and Chubu", "名古屋・岐阜（中部）"), "setouchi": ("in Hiroshima und Setouchi", "in Hiroshima and Setouchi", "広島・瀬戸内"),
}
X = {
    "jp": {
        "h1": ("Handwerk in Japan: alle Termine", "Craft events in Japan: all dates", "日本の工芸イベント一覧"),
        "ti": ("Handwerk in Japan: Märkte, Feste und Werkstätten {y}", "Craft events in Japan {y}: markets, festivals, workshops", "日本の工芸イベント {y}：陶器市、祭り、工房公開"),
        "h1r": ("Handwerk {wo}: Märkte, Feste, Ausstellungen", "Craft events {wo}", "{wo}の工芸イベント"),
        "tir": ("Handwerk {wo}: Termine {y}", "Craft events {wo} {y}", "{wo}の工芸イベント {y}"),
        "h1m": ("Handwerk in Japan im {m}", "Craft events in Japan in {m}", "{m}の日本の工芸イベント"),
        "le": ("{n} Termine rund um Handwerk und Feste in Japan: Keramikmärkte, offene Werkstätten, Volksfeste, Feuerwerke und Ausstellungen, jeweils mit Ort, Datum und Link zum Veranstalter.",
               "{n} events around craft and festivals in Japan: pottery fairs, open workshops, matsuri, fireworks and exhibitions, each with place, date and a link to the organiser.",
               "日本の手仕事と祭りに出会える催し{n}件。陶器市、オープンファクトリー、祭り、花火大会、展覧会の会場、日程、公式サイトを掲載しています。"),
        "ler": ("{n} Termine rund um japanisches Handwerk {wo}, jeweils mit Ort, Datum und Link zum Veranstalter.", "{n} events around Japanese craft {wo}, each with place, date and a link to the organiser.", "{wo}で手仕事に出会える催し{n}件。会場、日程、公式サイトを掲載しています。"),
        "lem": ("{n} Termine rund um japanisches Handwerk beginnen im {m}.", "{n} events around Japanese craft start in {m}.", "{m}に始まる工芸の催し{n}件。"),
        "map": ("Auf der Karte ansehen", "See on the map", "地図で見る"), "co": ("Japan", "Japan", "日本"),
    },
    "de": {
        "h1": ("Japan-Veranstaltungen in Deutschland: alle Termine", "Japan events in Germany: all dates", "ドイツの日本関連イベント一覧"),
        "ti": ("Japan-Veranstaltungen in Deutschland {y}: alle Termine", "Japan events in Germany {y}: all dates", "ドイツの日本関連イベント {y}"),
        "h1r": ("Japan-Veranstaltungen {wo}", "Japan events {wo}", "{wo}の日本関連イベント"),
        "tir": ("Japan-Veranstaltungen {wo}: Termine {y}", "Japan events {wo} {y}", "{wo}の日本関連イベント {y}"),
        "h1m": ("Japan-Veranstaltungen in Deutschland im {m}", "Japan events in Germany in {m}", "{m}のドイツの日本関連イベント"),
        "le": ("{n} Termine mit Japanbezug in ganz Deutschland: Ausstellungen, Feste, Märkte, Konzerte und Messen, jeweils mit Ort, Datum und Link zum Veranstalter.",
               "{n} events with a Japanese theme across Germany: exhibitions, festivals, markets, concerts and trade fairs, each with place, date and a link to the organiser.",
               "ドイツ各地の日本関連イベント{n}件。展覧会、祭り、市、コンサート、見本市の会場、日程、公式サイトを掲載しています。"),
        "ler": ("{n} Termine mit Japanbezug {wo}, jeweils mit Ort, Datum und Link zum Veranstalter.", "{n} events with a Japanese theme {wo}, each with place, date and a link to the organiser.", "{wo}の日本関連イベント{n}件。会場、日程、公式サイトを掲載しています。"),
        "lem": ("{n} Termine mit Japanbezug beginnen im {m}.", "{n} events with a Japanese theme start in {m}.", "{m}に始まる日本関連イベント{n}件。"),
        "map": ("Auf der Karte ansehen", "See on the map", "地図で見る"), "co": ("Deutschland", "Germany", "ドイツ"),
    },
    "run": ("Läuft bereits", "On now", "開催中"), "runm": ("Läuft im {m} noch", "Still running in {m}", "{m}も開催中"), "start": ("Beginnt im {m}", "Starting in {m}", "{m}に始まる催し"),
    "major": ("Großereignisse", "Major events", "大型イベント"), "rad": ("Erwartet, Datum noch offen", "Expected, date still open", "開催見込み（日程未定）"),
    "perm": ("Das ganze Jahr", "All year round", "一年を通して"), "tent": ("vorläufig", "provisional", "予定"), "open": ("Termin folgt", "date to follow", "日程未定"), "sold": ("ausverkauft", "sold out", "完売"),
    "web": ("Zur Website", "Visit website", "公式サイト"), "cal": ("Im Kalender öffnen", "Open in the calendar", "カレンダーで開く"),
    "regs": ("Nach Region", "By region", "地域別"), "mons": ("Nach Monat", "By month", "月別"), "all": ("Alle Termine", "All dates", "すべての催し"),
    "stand": ("Stand", "As of", "更新"), "home": ("Kalender", "Calendar", "カレンダー"), "other": ("Anderes Land", "Other country", "ほかの国"),
    "imp": ("Impressum", "Imprint", "運営者情報"), "priv": ("Datenschutz", "Privacy", "プライバシー"), "taxi": ("Adresse für Taxi und Karte", "Address for taxi and maps", "所在地"),
    "note": ("Angaben nach Veröffentlichungen der Veranstalter, ohne Gewähr. Bitte prüfe Termine vor dem Besuch auf der offiziellen Seite.", "Details as published by the organisers, without guarantee. Please check dates on the official website before you go.", "主催者の発表に基づく情報です。お出かけ前に公式サイトをご確認ください。"),
    "miss": ("Termin fehlt? Hier melden", "Event missing? Tell us", "掲載されていない催しを知らせる"), "skip": ("Zum Inhalt", "Skip to content", "本文へ"), "none": ("Für diesen Zeitraum ist noch nichts eingetragen.", "Nothing listed for this period yet.", "この期間の掲載はまだありません。"),
    "lists": ("Alle Termine als Liste", "All dates as a list", "一覧ページ"),
}
esc = lambda s: html.escape(str("" if s is None else s), quote=True)
D = lambda s: dt.date.fromisoformat(s[:10])
def T(o, l): return "" if o is None else o if isinstance(o, str) else (o.get(l) or o.get("en") or o.get("de") or o.get("ja") or "")
def x(k, l, c=None): return (X[c] if c else X)[k][LI[l]]
def web(u): return u if re.match(r"https?://", u or "") else ""

# ---------- Datum, gleiche Regeln wie im Kalender ----------
def dm(d, y, l): return f"{d.day}.{d.month}." + (str(d.year) if y else "") if l == "de" else f"{d.day} {MON[1][d.month - 1][:3]}" + (f" {d.year}" if y else "") if l == "en" else (f"{d.year}年" if y else "") + f"{d.month}月{d.day}日"
def my(y, m, l): return f"{y}年{m}月" if l == "ja" else f"{MON[LI[l]][m - 1]} {y}"
def when(e, l):
    a, b, st = D(e["start"]), D(e["end"]), e["st"]
    if st == "month": return my(a.year, a.month, l)
    if st == "season" and e["season"]: return T(e["season"], l)
    if st == "until": return dm(b, True, l) + "まで" if l == "ja" else ("bis " if l == "de" else "until ") + dm(b, True, l)
    if a == b: return dm(a, True, l) + f"（{WD[2][a.weekday()]}）" if l == "ja" else WD[LI[l]][a.weekday()] + (", " if l == "de" else " ") + dm(a, True, l)
    if l == "ja": return dm(a, True, l) + "〜" + dm(b, a.year != b.year, l)
    same = (a.year, a.month) == (b.year, b.month)
    return (str(a.day) + ("." if l == "de" else "") if same else dm(a, a.year != b.year, l)) + (" bis " if l == "de" else " to ") + dm(b, True, l)

# ---------- Karte: Region aus Präfektur, Stadt oder Koordinaten, gleiche Regeln wie locate() in der Vorlage ----------
class Land:
    def __init__(s, k, cfg, maps, data, today):
        s.k, s.c, s.m, s.d, s.today, s._p = k, cfg, maps, data, today, {}
        ti = today.isoformat(); adapt = s.koyomi if cfg["adapter"] == "koyomi" else s.kogei
        ev = [adapt(e) for e in data["events"] if e.get("id") and e.get("title") and re.match(r"\d{4}-\d\d-\d\d", e.get("start", "")) and e.get("status") != "cancelled"]
        s.ev = sorted((e for e in ev if e["end"] >= ti), key=lambda e: (e["start"], e["end"], e["id"]))
        s.rad = sorted((r for r in map(s.radar, data.get("radar", [])) if s.fresh(r["exp"])), key=lambda r: (r["exp"] or "9", r["id"]))
        s.perm = [s.place(dict(title=r["title"], sum=r.get("summary") or r.get("rule"), rule=T(r.get("hours"), "de") and r.get("hours"), url=r.get("url")), r) for r in data.get("permanent", []) + data.get("recurring", [])]
        s.stand = D(data["meta"]["updated"])
    def fresh(s, q): m = re.fullmatch(r"(\d{4})-(\d\d)", q or ""); return not m or s.today < dt.date(int(m[1]), int(m[2]), 1) - dt.timedelta(28)
    def place(s, o, e):
        """Ort in allen drei Sprachen und Region"""
        if s.k == "de":
            city, sub = e.get("city") or "Berlin", e.get("district") or ""; nm = lambda q, l: (s.c["names"].get(q) or {}).get(l) or (s.c["names"].get(q) or {}).get("de") or q
            ll = (e["lon"], e["lat"]) if isinstance(e.get("lat"), (int, float)) and isinstance(e.get("lon"), (int, float)) else s.c["places"].get(city)
            o["city"] = {l: nm(city, l) + ((("・" if l == "ja" else ", ") + (sub if l == "de" or sub not in s.c["names"] else nm(sub, l))) if sub and sub != city and sub.lower() != "bundesweit" else "") for l in LANGS}
            o["loc"], area = {l: nm(city, l) for l in LANGS}, None
        else:
            pf = e.get("prefecture") or {}; ct = e.get("city") or {}; ll = (e["lng"], e["lat"]) if isinstance(e.get("lat"), (int, float)) and isinstance(e.get("lng"), (int, float)) and 24 <= e["lat"] <= 46 and 122 <= e["lng"] <= 154 else None
            o["city"] = {l: (T(pf, l) + T(ct, l) if T(pf, l) not in T(ct, l) else T(ct, l)) if l == "ja" else T(ct, l) + (f" ({T(pf, l)})" if T(pf, l) and T(pf, l) not in T(ct, l) else "") for l in LANGS}
            o["loc"], area, city = {l: T(ct, l) for l in LANGS}, pf.get("ja") if pf.get("ja") in s.c["names"] else None, None
        area = area or (s.at(s.c["overview"], ll) if ll else None); o["ll"], o["reg"] = ll, None
        for r in s.c["regions"]:
            m = s.m[r["k"]]
            if (city == r["city"]) if r.get("city") else (area in m["areas"]) if m.get("areas") else (ll and s.at(r["k"], ll)): o["reg"] = r["k"]; break
        return o
    def at(s, k, ll):
        m = s.m[k]; lo, la = ll
        if m.get("inset") and la < m["inset"]["lat"]: lo += m["inset"]["dx"]; la += m["inset"]["dy"]
        px, py = (lo - m["L0"]) * m["K"] * m["sc"], (m["LA1"] - la) * m["sc"]
        for n, d in m["poly"].items():
            if (k, n) not in s._p: s._p[k, n] = [[tuple(map(float, q.split(","))) for q in r.replace("Z", "").split("L")] for r in d.split("M") if r]
            c = False
            for r in s._p[k, n]:
                j = len(r) - 1
                for i in range(len(r)):
                    if (r[i][1] > py) != (r[j][1] > py) and px < (r[j][0] - r[i][0]) * (py - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]: c = not c
                    j = i
            if c: return n
        return None
    def koyomi(s, e):
        o = s.base(e, e.get("category"), T(e.get("price"), "de") and e.get("price"), e.get("address"))
        def ven(l):
            v = T(e.get("venue"), l)
            for w in (s.c.get("venueWords") or []) if l != "de" else []: v = v.replace(w[0], w[LI[l]])
            return v
        o["venue"] = {l: ven(l) for l in LANGS}; o["note"] = None; return s.place(o, e)
    def kogei(s, e):
        o = s.base(e, e.get("type"), e.get("admission"), e.get("address_ja")); o["venue"] = {l: T(e.get("venue"), l) for l in LANGS}
        o["note"] = e.get("practical"); return s.place(o, e)
    def base(s, e, cat, price, addr): return dict(id=e["id"], title=e["title"], sum=e.get("summary"), why=e.get("why"), start=e["start"][:10], end=(e.get("end") or e["start"])[:10], st=e.get("date_status"), season=e.get("season_label"), time=e.get("time"), cat=cat, price=price, addr=addr, url=e.get("url"), org=e.get("organizer"), major=e.get("scale") == "major", sold=e.get("status") == "sold_out", exact=e.get("geo_precision") == "venue" or "lon" in e)
    def radar(s, r): return s.place(dict(id=r["id"], title=r["title"], sum=r.get("hint") or r.get("typical"), exp=r.get("expected_month") or r.get("expected"), url=r.get("url")), r)

# ---------- Bausteine ----------
def ort(e, l): v = [e["venue"][l], e["city"][l]]; return " · ".join(dict.fromkeys(q for q in v if q))
def tags(e, l): return [x(q, l) for q, on in (("tent", e["st"] == "tentative"), ("open", e["st"] in ("month", "season")), ("sold", e["sold"])) if on]
def zeit(e, l):
    if e["st"] in ("month", "season"): return esc(when(e, l))
    return f'<time datetime="{e["end"] if e["st"] == "until" else e["start"]}">{esc(when(e, l))}</time>'
def entry(L, e, l, up):
    t = "".join(f" <em>{esc(q)}</em>" for q in tags(e, l)); cat = T(L.c["cats"].get(e["cat"]), l)
    price = None if e["note"] else T(e["price"], l)
    meta = [T(e["time"], l), (x("taxi", l) + ": " if L.k == "jp" and l != "ja" else "") + T(e["addr"], l) if e["addr"] else "", price]
    app = f'{up}{APP[L.k]}?lang={l}#e/{esc(e["id"])}'
    return (f'<article id="{esc(e["id"])}"><p class="d">{zeit(e, l)}{t}</p><div><h3>{esc(T(e["title"], l))}</h3><p class="o">{esc(ort(e, l))}{f" · {esc(cat)}" if cat else ""}</p>'
            + "".join(f"<p>{esc(T(q, l))}</p>" for q in (e["why"], e["sum"], e["note"]) if T(q, l)) + (f'<p class="m">{"<br>".join(esc(q) for q in meta if q)}</p>' if any(meta) else "")
            + '<p class="a">' + (f'<a href="{esc(web(e["url"]))}" rel="noopener">{x("web", l)}</a>' if web(e["url"]) else "") + f'<a href="{app}">{x("cal", l)}</a></p></div></article>')
def small(e, l, d): return f'<li><b>{esc(T(e["title"], l))}</b><span>{esc(d)}{" · " if d else ""}{esc(e["city"][l])}</span>' + (f'<p>{esc(T(e["sum"], l))}</p>' if T(e["sum"], l) else "") + (f'<a href="{esc(web(e["url"]))}" rel="noopener">{x("web", l)}</a>' if web(e["url"]) else "") + "</li>"
def exp(r, l): m = re.fullmatch(r"(\d{4})-(\d\d)", r["exp"] or ""); return (my(int(m[1]), int(m[2]), l) + "ごろ" if l == "ja" else ("etwa " if l == "de" else "around ") + my(int(m[1]), int(m[2]), l)) if m else (r["exp"] or "")
def ld_event(L, e, l, home):
    """Nur bestätigte Termine: ein vorläufiges Datum soll keine Maschine als sicher weitergeben."""
    if e["st"] not in ("confirmed", "until"): return None
    ad = {"@type": "PostalAddress", "addressLocality": e["loc"][l], "addressCountry": "DE" if L.k == "de" else "JP"}
    if e["addr"]: ad["streetAddress"] = T(e["addr"], l)
    loc = {"@type": "Place", "name": e["venue"][l] or e["city"][l], "address": ad}
    if e["ll"] and e["exact"]: loc["geo"] = {"@type": "GeoCoordinates", "latitude": e["ll"][1], "longitude": e["ll"][0]}
    o = {"@type": "Event", "@id": f'{U}{home}#{e["id"]}', "name": T(e["title"], l), "startDate": e["start"], "endDate": e["end"], "eventStatus": "https://schema.org/EventScheduled", "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "location": loc, "description": T(e["sum"], l)}
    if web(e["url"]): o["url"] = e["url"]
    if T(e["org"], l): o["organizer"] = {"@type": "Organization", "name": T(e["org"], l)}
    return o
CSS = """*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}body{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 var(--sans);-webkit-font-smoothing:antialiased}h1,h2,h3,p,ul{margin:0}a{color:inherit;text-underline-offset:3px}:focus-visible{outline:3px solid var(--shu);outline-offset:2px}
:root{--paper:#dfd8cc;--card:#f3eee5;--ink:#1c1c1a;--ink2:#514e47;--line:#b7aea2;--edge:#857b6e;--shu:#914c3b;--shu2:#733a2d;--soft:#eadbd1;--gold:#a96f45;--gold2:#7f4d20;--night:#2a2723;--serif:"Fraunces","Noto Serif JP","Hiragino Mincho ProN","Yu Mincho","Times New Roman",serif;--sans:"Inter Tight","Noto Sans JP","Hiragino Sans","Yu Gothic",system-ui,sans-serif;--kanji:"Craftkai Kanji","Noto Serif JP","Hiragino Mincho ProN","Yu Mincho",serif}
.w{max-width:900px;margin:0 auto;padding:0 20px}.skip{position:absolute;left:-999px}.skip:focus{left:8px;top:8px;background:var(--ink);color:#fff;padding:12px 18px;z-index:9}
.site{border-bottom:1px solid var(--line)}.site .w{display:flex;align-items:center;flex-wrap:wrap;gap:4px 18px;padding-top:12px;padding-bottom:12px}.logo{text-decoration:none;min-height:44px;display:flex;align-items:center;margin-right:auto}.logo b{font:500 30px/1 var(--serif);letter-spacing:-.025em}.logo i{font:400 23px/1 var(--kanji);color:var(--gold);margin-left:7px}
.lang{display:flex;border:1px solid var(--edge)}.lang a,.lang b{min-width:44px;height:44px;padding:0 11px;font-size:14px;font-weight:500;display:flex;align-items:center;justify-content:center;text-decoration:none}.lang>*+*{border-left:1px solid var(--line)}.lang b{background:var(--ink);color:var(--card)}
.sn{flex:0 0 100%;display:flex;gap:0 28px;overflow-x:auto;scrollbar-width:none}.sn a{flex:none;display:flex;align-items:center;min-height:44px;min-width:44px;text-decoration:none;font-size:11.52px;letter-spacing:.24em;text-transform:uppercase;color:var(--ink2)}.sn a:hover{color:var(--ink)}.sn .on{color:var(--gold2)}
.bc{font-size:14px;color:var(--ink2);padding:16px 0 0}.bc a{display:inline-block;padding:6px 0}h1{font:400 40px/1.15 var(--serif);letter-spacing:-.02em;margin:6px 0 12px;text-wrap:balance}.le{font-size:18px;max-width:64ch}.le+.le{margin-top:8px;font-size:16px}.st{font-size:14px;color:var(--ink2);margin-top:8px}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:0 18px;background:var(--shu);color:#fff;text-decoration:none;margin:18px 0 6px}.btn:hover{background:var(--shu2)}
.nv{margin-top:18px}.nv h2{font:500 14px/1.4 var(--sans);color:var(--ink2);margin:12px 0 6px}.nv ul{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}.nv a,.nv b{display:flex;align-items:center;min-height:44px;padding:0 13px;border:1px solid var(--edge);background:var(--card);text-decoration:none;font-size:15px;font-weight:400}.nv a:hover{background:var(--soft)}.nv b{background:var(--ink);color:var(--card);border-color:var(--ink)}
.g>h2{font:400 26px/1.25 var(--serif);margin:36px 0 10px}article{display:grid;grid-template-columns:190px minmax(0,1fr);gap:4px 22px;background:var(--card);border:1px solid var(--line);margin-top:-1px;padding:16px 18px;scroll-margin-top:12px}article:target{background:var(--soft)}article h3{font:400 20px/1.3 var(--serif)}article p{margin-top:6px;max-width:66ch}article .d{margin:2px 0 0;font-weight:500;font-size:15px}.d em{display:block;font-style:normal;font-weight:400;font-size:14px;color:var(--shu2)}.o,.m{color:var(--ink2);font-size:15px}article .o{margin-top:2px}.a a{display:inline-flex;align-items:center;min-height:44px;margin-right:20px;color:var(--shu2);font-weight:500}
.li{list-style:none;padding:0;background:var(--card);border:1px solid var(--line)}.li li{padding:12px 18px}.li li+li{border-top:1px solid #d6cec1}.li b{font-weight:600;margin-right:10px}.li span{color:var(--ink2);font-size:15px}.li p{font-size:15px}.li a{display:inline-flex;align-items:center;min-height:44px;color:var(--shu2);font-weight:500}
.no{font-size:14.5px;color:var(--ink2);padding:26px 0 34px}.no a{display:inline-block;padding:10px 0}footer{background:var(--night);color:#f3eee5}footer .w{display:flex;flex-wrap:wrap;align-items:center;gap:4px 24px;padding-top:14px;padding-bottom:14px}footer b{font:400 17px var(--serif);margin-right:auto}footer a{display:flex;align-items:center;min-height:44px;color:#e4dccf;font-size:14px}
@media(max-width:640px){.w{padding-left:14px;padding-right:14px}h1{font-size:30px}.le{font-size:17px}article{grid-template-columns:minmax(0,1fr);margin-left:-14px;margin-right:-14px;border-left:0;border-right:0;padding:14px}.d em{display:inline;margin-left:8px}.li{margin:0 -14px;border-left:0;border-right:0}.li li{padding:12px 14px}.g>h2{font-size:23px}}"""

NAV = (("/articles", {"de": "Artikel", "en": "Articles", "ja": "記事"}), ("/workshops", {"de": "Workshops", "en": "Workshops", "ja": "ワークショップ"}), ("/kogei", {"de": "Kogei", "en": "Kogei", "ja": "工芸"}), ("", {"de": "Kalender", "en": "Calendar", "ja": "カレンダー"}), ("/services", {"de": "Dienste", "en": "Services", "ja": "サービス"}))   # wie NAV in shared/template.html
def shell(fonts, up, l, title, desc, path, alts, index, crumbs, ld, body, img):
    j = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    bc = {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": U + p} for i, (n, p) in enumerate(crumbs)]}
    head = "".join(f'<link rel="alternate" hreflang="{q}" href="{U}{p}">\n' for q, p in list(alts.items()) + [("x-default", alts["en"])]) if index else '<meta name="robots" content="noindex,follow">\n'
    og = "".join(f'<meta property="og:{a}" content="{esc(b)}">\n' for a, b in (("type", "website"), ("site_name", "Craftkai"), ("title", title), ("description", desc), ("url", U + path), ("image", U + img)))
    lg = "".join(f'<b lang="{q}" aria-current="page">{n}</b>' if q == l else f'<a href="{up}{alts[q]}" lang="{q}" hreflang="{q}">{n}</a>' for q, n in (("de", "DE"), ("en", "EN"), ("ja", "日本語")))
    sn = "".join(f'<a href="{"https://craftkai.com" + h if h else up + ("?lang=" + l)}"{"" if h else ' class="on"'}>{n[l]}</a>' for h, n in NAV)
    cr = " › ".join(f'<a href="{up}{p}">{esc(n)}</a>' if i < len(crumbs) - 1 else f"<span>{esc(n)}</span>" for i, (n, p) in enumerate(crumbs))
    return f"""<!DOCTYPE html>
<html lang="{l}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Craftkai</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{U}{path}">
{head}{og}<meta name="twitter:card" content="summary_large_image">
<style>
{fonts}{CSS}
</style>
<script type="application/ld+json">{j({"@context": "https://schema.org", "@graph": [bc] + ld})}</script>
</head>
<body>
<a class="skip" href="#main">{x("skip", l)}</a>
<header class="site"><div class="w"><a class="logo" href="https://craftkai.com/"><b>Craftkai</b><i lang="ja">会</i></a><nav class="lang" aria-label="Sprache / Language / 言語">{lg}</nav><nav class="sn" aria-label="Craftkai">{sn}</nav></div></header>
<main class="w" id="main">
<nav class="bc" aria-label="Breadcrumb">{cr}</nav>
{body}
</main>
<footer><div class="w"><b>Craftkai.com</b><a href="https://craftkai.com/impressum">{x("imp", l)}</a><a href="https://craftkai.com/datenschutz">{x("priv", l)}</a><span>© Craftkai</span></div></footer>
</body>
</html>
"""

def months(today): return [(today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12 + 1) for i in range(12)]
def wo(L, r, l): return WO[r["k"]][LI[l]] if r["k"] in WO else ("" if l == "ja" else "in ") + T(r["name"], l)
def years(evs, today): y = sorted({today.year} | {int(e["start"][:4]) for e in evs if int(e["start"][:4]) >= today.year}); return str(y[0]) if len(y) == 1 else f"{y[0]}/{y[-1]}"
def views(L):
    """Alle Listenseiten eines Landes, ohne Sprache: (Art, Schlüssel, Termine)"""
    yield "all", None, L.ev
    for r in L.c["regions"]: yield "reg", r, [e for e in L.ev if e["reg"] == r["k"]]
    for y, m in months(L.today):
        a, b = f"{y}-{m:02}", f"{y}-{m:02}-01"; yield "mon", (y, m), [e for e in L.ev if e["start"][:7] == a or (e["start"] < b and e["end"] >= b and e["st"] not in ("month", "season"))]
def path(L, l, art, key): return ROOTS[L.k, l] + ("" if art == "all" else key["k"] + "/" if art == "reg" else MSLUG[l][key[1] - 1] + "/")
def groups(L, art, key, evs, l):
    if art == "mon":
        a = f"{key[0]}-{key[1]:02}"; m = my(*key, l)
        return [(x("start", l).format(m=m), [e for e in evs if e["start"][:7] == a]), (x("runm", l).format(m=m), [e for e in evs if e["start"][:7] < a])]
    cur = L.today.isoformat()[:7]; g = [(x("run", l), [e for e in evs if e["start"][:7] < cur])]
    for q in sorted({e["start"][:7] for e in evs if e["start"][:7] >= cur}): g.append((my(int(q[:4]), int(q[5:]), l), [e for e in evs if e["start"][:7] == q]))
    return g
def one(L, fonts, l, art, key, evs, sizes):
    p = path(L, l, art, key); up = "../" * p.count("/"); c = L.k; y = years(evs, L.today); home = ROOTS[c, l]
    if art == "all": h1, ti, le = x("h1", l, c), x("ti", l, c).format(y=y), x("le", l, c).format(n=len(evs))
    elif art == "reg": w = wo(L, key, l); h1, ti, le = x("h1r", l, c).format(wo=w), x("tir", l, c).format(wo=w, y=y), x("ler", l, c).format(wo=w, n=len(evs))
    else: w = my(*key, l); h1 = ti = x("h1m", l, c).format(m=w); le = x("lem", l, c).format(n=sum(e["start"][:7] == f"{key[0]}-{key[1]:02}" for e in evs), m=w)
    one1 = {"de": ("1 Termine", "1 Termin"), "en": ("1 events", "1 event")}.get(l)
    if one1 and le.startswith(one1[0] + " "): le = le.replace(*one1).replace(" beginnen ", " beginnt ").replace(" start in ", " starts in ")
    big = [e for e in evs if e["major"] and e["st"] == "confirmed" and (art != "mon" or e["start"][:7] == f"{key[0]}-{key[1]:02}")][:4]
    au, km, zu, tr, pt, dp = ("（", "、", "）", "、", "。", "：") if l == "ja" else (" (", ", ", ")", "; ", ".", ": "); eine = art == "reg" and key.get("city")   # Stadtseite: Ort nicht wiederholen
    lead2 = f'<p class="le">{x("major", l)}{dp}' + tr.join(f'<a href="#{esc(e["id"])}">{esc(T(e["title"], l))}</a>{au}{esc(when(e, l))}{"" if eine else km + esc(e["loc"][l])}{zu}' for e in big) + pt + "</p>" if big else ""
    st = f"{L.stand.year}年{L.stand.month}月{L.stand.day}日" if l == "ja" else f"{L.stand.day}{'.' if l == 'de' else ''} {MON[LI[l]][L.stand.month - 1]} {L.stand.year}"
    hs = f"#map/{key['k']}" if art == "reg" else ""
    chips = lambda ks: "".join(f"<li><b aria-current=\"page\">{esc(n)}</b></li>" if on else f'<li><a href="{up}{q}">{esc(n)}</a></li>' for n, q, on in ks)
    rg = [(T(r["name"], l), path(L, l, "reg", r), art == "reg" and key is r) for r in L.c["regions"]]; mo = [(my(*q, l), path(L, l, "mon", q), art == "mon" and key == q) for q in months(L.today) if sizes["mon", q[1]]]
    if art != "all": rg.insert(0, (x("all", l), home, False))
    nav = f'<nav class="nv"><h2>{x("regs", l)}</h2><ul>{chips(rg)}</ul><h2>{x("mons", l)}</h2><ul>{chips(mo)}</ul></nav>'
    sec = "".join(f'<section class="g"><h2>{esc(n)}</h2>{"".join(entry(L, e, l, up) for e in g)}</section>' for n, g in groups(L, art, key, evs, l) if g) or f'<p class="le" style="margin-top:28px">{x("none", l)}</p>'
    inr = lambda q: art == "all" or art == "reg" and q["reg"] == key["k"]
    rd = [r for r in L.rad if inr(r) or art == "mon" and r["exp"] == f"{key[0]}-{key[1]:02}"]; pm = [q for q in L.perm if inr(q)]
    if rd: sec += f'<section class="g"><h2>{x("rad", l)}</h2><ul class="li">{"".join(small(r, l, exp(r, l)) for r in rd)}</ul></section>'
    if pm: sec += f'<section class="g"><h2>{x("perm", l)}</h2><ul class="li">{"".join(small(q, l, "") for q in pm)}</ul></section>'
    ot = "de" if c == "jp" else "jp"
    body = (f'<h1>{esc(h1)}</h1>\n<p class="le">{esc(le)}</p>\n{lead2}<p class="st">{x("stand", l)}: <time datetime="{L.stand}">{st}</time></p>\n<a class="btn" href="{up}{APP[c]}?lang={l}{hs}">{x("map", l, c)}</a>\n{nav}\n{sec}\n'
            f'<div class="no"><p>{x("note", l)}</p><p><a href="{up}melden/?land={c}&amp;lang={l}">{x("miss", l)}</a> · <a href="{up}{ROOTS[ot, l]}">{esc(x("h1", l, ot))}</a></p></div>')
    ld = [{"@type": "CollectionPage", "@id": U + p, "url": U + p, "name": h1, "description": le, "inLanguage": l, "dateModified": str(L.stand), "publisher": {"@type": "Organization", "name": "Craftkai", "url": "https://craftkai.com/"}}]
    own = [e for e in evs if art != "mon" or e["start"][:7] == f"{key[0]}-{key[1]:02}"]; ld += [q for q in (ld_event(L, e, l, home) for e in own) if q]
    crumbs = [(x("home", l), APP[c]), (x("co", l, c), home)] + ([] if art == "all" else [(T(key["name"], l) if art == "reg" else my(*key, l), p)])
    alts = {q: path(L, q, art, key) for q in LANGS}
    return p, shell(fonts("../" * p.count("/") + "fonts/"), up, l, ti, le, p, alts, len(evs) >= MIN, crumbs, ld, body, f"bilder/teilen-{c}.png"), len(evs) >= MIN, alts

def block(L):
    """Schlichte Liste für docs/index.html und docs/deutschland/index.html, deutsch wie die Startsprache der Seite"""
    l, up = "de", "../" * APP[L.k].count("/"); h = f'<h2>{x("h1", l, L.k)}</h2><p>{esc(x("le", l, L.k).format(n=len(L.ev)))} {x("stand", l)}: {dm(L.stand, True, l)}</p>'
    link = lambda p, n, a="": f'<li><a href="{up}{p}"{a}>{esc(n)}</a></li>'
    h += f'<h3>{x("lists", l)}</h3><ul>' + link(ROOTS[L.k, "de"], x("h1", "de", L.k)) + "".join(link(path(L, l, "reg", r), x("h1r", l, L.k).format(wo=wo(L, r, l))) for r in L.c["regions"]) + "".join(link(path(L, l, "mon", k), x("h1m", l, L.k).format(m=my(*k, l))) for a, k, e in views(L) if a == "mon" and len(e) >= MIN) + "".join(link(ROOTS[L.k, q], x("h1", q, L.k), f' lang="{q}" hreflang="{q}"') for q in ("en", "ja")) + "</ul>"
    for n, g in groups(L, "all", None, L.ev, l):
        if g: h += f"<h3>{esc(n)}</h3><ul>" + "".join(f'<li>{zeit(e, l)}{"".join(f" ({q})" for q in tags(e, l))}: <a href="{up}{ROOTS[L.k, l]}#{esc(e["id"])}">{esc(T(e["title"], l))}</a>, {esc(ort(e, l))}</li>' for e in g) + "</ul>"
    return f'<div id="lesbar">{h}</div>'

def pages(lands, out, fonts):
    """Schreibt alle Listenseiten, sitemap.xml und robots.txt. Gibt die Zahl der Seiten zurück."""
    out = pathlib.Path(out); n = 0; sm = []
    for L in lands:
        sm.append((APP[L.k], None, L.stand)); vs = list(views(L)); sizes = {("mon", k[1]): len(e) for a, k, e in vs if a == "mon"}
        for art, key, evs in vs:
            for l in LANGS:
                p, h, index, alts = one(L, fonts, l, art, key, evs, sizes); f = out / p / "index.html"; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(h, encoding="utf-8"); n += 1
                if index: sm.append((p, alts, L.stand))
    alt = lambda a: "".join(f'<xhtml:link rel="alternate" hreflang="{q}" href="{U}{v}"/>' for q, v in list(a.items()) + [("x-default", a["en"])]) if a else ""
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' + "".join(f"<url><loc>{U}{p}</loc><lastmod>{d}</lastmod>{alt(a)}</url>\n" for p, a, d in sm) + "</urlset>\n", encoding="utf-8")
    (out / "robots.txt").write_text(f"# Suchmaschinen und KI-Suchen sind willkommen\nUser-agent: *\nAllow: /\n\nSitemap: {U}sitemap.xml\n", encoding="utf-8")
    return n
