#!/usr/bin/env python3
"""Baut shared/maps_jp.json und shared/maps_de.json (nur nötig, wenn sich Grenzen ändern).

    python3 shared/geo/build_maps.py <Ordner mit den Quelldateien> <regions.json aus koyomi-events>

Quellen:
  smri_pref.json   Präfekturen Japans, 国土数値情報（行政区域データ）国土交通省, bearbeitet durch SmartNews Media
                   Research Institute, github.com/smartnews-smri/japan-topography (s0010/prefectures.json)
  ne_10m_lakes.geojson   Natural Earth (gemeinfrei)
  berlin.geojson   Ortsteile, Geoportal Berlin / ALKIS Berlin Ortsteile (Datenlizenz Deutschland), aus github.com/codeforgermany/click_that_hood
  lk.json          Kreise, © GeoBasis-DE / BKG 2019 (Daten verändert)
Punkte für Termine stehen NICHT hier: sie entstehen im Browser aus den Koordinaten der Termine.
"""
import json, math, pathlib, sys
import shapely
from shapely.geometry import shape, box
from shapely.ops import unary_union
from shapely.affinity import translate
SRC = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(__file__).resolve().parent.parent
load = lambda n: json.loads((SRC / n).read_text(encoding="utf-8"))["features"]
clean = lambda g: shapely.make_valid(g).buffer(0)
polys = lambda g: [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon"]

def frame(geoms, W=880, pad=.015, bounds=None):
    a, b, c, d = bounds or unary_union(list(geoms)).bounds; k = math.cos(math.radians((b + d) / 2))
    px = (c - a) * pad; a -= px; c += px; b -= px * k; d += px * k; sc = W / ((c - a) * k)
    return dict(W=W, H=round((d - b) * sc), L0=round(a, 5), LA1=round(d, 5), K=round(k, 6), sc=round(sc, 3))
P = lambda f, x, y: ((x - f["L0"]) * f["K"] * f["sc"], (f["LA1"] - y) * f["sc"])
def path(f, g, amin):
    out = ""
    ps = sorted(polys(g), key=lambda p: -p.area)
    for i, p in enumerate(ps):
        if i and p.area < amin: continue
        for r in [p.exterior, *[q for q in p.interiors if shapely.Polygon(q).area > amin]]:
            pts = []
            for q in r.coords[:-1]:
                z = "%.1f,%.1f" % P(f, *q[:2])
                if not pts or pts[-1] != z: pts.append(z)
            if len(pts) > 2: out += "M" + "L".join(pts) + "Z"
    return out
def build(parts, tol, amin, W=880, clip=None, extra=None, bounds=None):
    names = list(parts); gs = [clean(parts[n]) for n in names]
    if clip: gs = [g.intersection(clip) for g in gs]
    keep = [i for i, g in enumerate(gs) if not g.is_empty]
    names = [names[i] for i in keep]; gs = [shapely.MultiPolygon(polys(gs[i])) for i in keep]
    simp = dict(zip(names, shapely.coverage_simplify(gs, tol)))
    f = frame(simp.values(), W, bounds=bounds)
    o = dict(f); o["poly"] = {n: path(f, g, amin) for n, g in simp.items()}
    o["lab"] = {n: [round(v, 1) for v in P(f, *shapely.maximum_inscribed_circle(max(polys(g), key=lambda p: p.area)).coords[0])] for n, g in simp.items()}
    if extra: o.update(extra(f))
    return o

# ---------- Japan ----------
pref = {x["properties"]["N03_001"]: shape(x["geometry"]) for x in load("smri_pref.json")}
assert len(pref) == 47
north = box(127, 29.6, 145.86, 46.5)   # touristisch relevanter Ausschnitt
lake = [shape(x["geometry"]) for x in load("ne_10m_lakes.geojson") if x["properties"].get("name") == "Biwa Ko"][0]
lk = lambda f: {"lakes": path(f, lake, 0)}
# Gesamtkarte: Südinseln (Amami, Okinawa) als Ausschnitt oben links, gleicher Maßstab
INS = dict(lat=29.6, dx=6.0, dy=14.9)      # Verschiebung in Grad
def shift(g):
    n = g.intersection(north); s = g.intersection(box(122.5, 24, 130.6, INS["lat"]))
    return unary_union([n, translate(s, INS["dx"], INS["dy"])])
jp = {"japan": build({n: shift(g) for n, g in pref.items()}, .016, .004, extra=lk, bounds=(128.55, 30.2, 145.9, 45.6))}
j = jp["japan"]; x0, y0 = P(j, 122.7 + INS["dx"], INS["lat"] + INS["dy"]); x1, y1 = P(j, 130.7 + INS["dx"], 23.9 + INS["dy"])
j["inset"] = {**INS, "box": [round(max(x0, 2)), round(max(y0, 2)), round(x1), round(y1)]}
R = {"kansai": "京都府 大阪府 奈良県 兵庫県 滋賀県 和歌山県", "kanto": "東京都 神奈川県 千葉県 埼玉県 茨城県 栃木県 群馬県",
     "kyushu": "福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県", "hokuriku": "石川県 富山県 福井県 新潟県",
     "chubu": "愛知県 岐阜県 静岡県 長野県 山梨県 三重県", "setouchi": "広島県 岡山県 山口県 鳥取県 島根県 香川県 愛媛県 徳島県 高知県"}
CL = {"kanto": box(138, 34.88, 141.5, 37.5), "kyushu": box(128, 30.95, 133, 35)}
for k, v in R.items():
    c = CL.get(k); jp[k] = build({n: pref[n] for n in v.split()}, .0045 if k != "kyushu" else .006, .0004, clip=c, extra=lk if k == "kansai" else None)
    jp[k]["areas"] = v.split()
(OUT / "maps_jp.json").write_text(json.dumps(jp, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

# ---------- Deutschland ----------
SN = {"01": "Schleswig-Holstein", "02": "Hamburg", "03": "Niedersachsen", "04": "Bremen", "05": "Nordrhein-Westfalen", "06": "Hessen", "07": "Rheinland-Pfalz", "08": "Baden-Württemberg", "09": "Bayern", "10": "Saarland", "11": "Berlin", "12": "Brandenburg", "13": "Mecklenburg-Vorpommern", "14": "Sachsen", "15": "Sachsen-Anhalt", "16": "Thüringen"}
L = {}
for x in load("lk.json"): L.setdefault(SN[x["properties"]["SN_L"]], []).append(clean(shape(x["geometry"])))
assert len(L) == 16
de = {"deutschland": build({n: unary_union(v) for n, v in L.items()}, .012, .002)}
de.update(json.loads(pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")))
BZ = {"Mitte": "Mitte,Moabit,Hansaviertel,Tiergarten,Wedding,Gesundbrunnen", "Friedrichshain-Kreuzberg": "Friedrichshain,Kreuzberg",
 "Pankow": "Prenzlauer Berg,Weißensee,Blankenburg,Heinersdorf,Karow,Stadtrandsiedlung Malchow,Pankow,Blankenfelde,Buch,Französisch Buchholz,Niederschönhausen,Rosenthal,Wilhelmsruh",
 "Charlottenburg-Wilmersdorf": "Charlottenburg,Wilmersdorf,Schmargendorf,Grunewald,Westend,Charlottenburg-Nord,Halensee",
 "Spandau": "Spandau,Haselhorst,Siemensstadt,Staaken,Gatow,Kladow,Hakenfelde,Falkenhagener Feld,Wilhelmstadt",
 "Steglitz-Zehlendorf": "Steglitz,Lichterfelde,Lankwitz,Zehlendorf,Dahlem,Nikolassee,Wannsee,Schlachtensee", "Tempelhof-Schöneberg": "Schöneberg,Friedenau,Tempelhof,Mariendorf,Marienfelde,Lichtenrade",
 "Neukölln": "Neukölln,Britz,Buckow,Rudow,Gropiusstadt", "Treptow-Köpenick": "Alt-Treptow,Plänterwald,Baumschulenweg,Johannisthal,Niederschöneweide,Altglienicke,Adlershof,Bohnsdorf,Oberschöneweide,Köpenick,Friedrichshagen,Rahnsdorf,Grünau,Müggelheim,Schmöckwitz",
 "Marzahn-Hellersdorf": "Marzahn,Biesdorf,Kaulsdorf,Mahlsdorf,Hellersdorf", "Lichtenberg": "Friedrichsfelde,Karlshorst,Lichtenberg,Falkenberg,Malchow,Wartenberg,Neu-Hohenschönhausen,Alt-Hohenschönhausen,Fennpfuhl,Rummelsburg",
 "Reinickendorf": "Reinickendorf,Tegel,Konradshöhe,Heiligensee,Frohnau,Hermsdorf,Waidmannslust,Lübars,Wittenau,Märkisches Viertel,Borsigwalde"}
o = {x["properties"]["name"]: clean(shape(x["geometry"])) for x in load("berlin.geojson")}; inv = {n: k for k, v in BZ.items() for n in v.split(",")}
print("Ortsteile ohne Zuordnung:", set(o) ^ set(inv))
bb = box(13.05, 52.3, 13.8, 52.7)
def water(f):
    ls = [shape(x["geometry"]) for x in load("ne_10m_lakes.geojson") if x["geometry"] and shape(x["geometry"]).intersects(bb)]
    rs = [shape(x["geometry"]).intersection(bb) for x in load("ne_10m_rivers_europe.geojson") if x["geometry"] and shape(x["geometry"]).intersects(bb)]
    rs = [l for r in rs for l in getattr(r, "geoms", [r]) if l.length]
    return {"lakes": "".join(path(f, clean(l), 0) for l in ls), "riv": "".join("M" + "L".join("%.1f,%.1f" % P(f, *q[:2]) for q in l.coords) for l in rs)}
b = build({k: unary_union([g for n, g in o.items() if inv.get(n) == k]).buffer(.0002).buffer(-.0002) for k in BZ}, .0008, .00002, extra=water)
b["pl"] = {n: [*(round(v, 1) for v in P(b, *g.representative_point().coords[0])), inv[n]] for n, g in o.items() if n in inv}
for k in BZ: b["pl"].setdefault(k, [*b["lab"][k], k])
b["pl"]["Treptow"] = b["pl"]["Alt-Treptow"]; b["pl"]["Hohenschönhausen"] = b["pl"]["Alt-Hohenschönhausen"]
de["berlin"] = b
# Rhein-Ruhr aus Kreisen; die Stadtbezirke von Düsseldorf aus koyomi-events werden hier nicht gebraucht
RR = {"05111": "Düsseldorf", "05112": "Duisburg", "05113": "Essen", "05114": "Krefeld", "05116": "Mönchengladbach", "05117": "Mülheim an der Ruhr", "05119": "Oberhausen", "05120": "Remscheid",
 "05122": "Solingen", "05124": "Wuppertal", "05158": "Kreis Mettmann", "05162": "Rhein-Kreis Neuss", "05166": "Kreis Viersen", "05170": "Kreis Wesel", "05314": "Bonn", "05315": "Köln", "05316": "Leverkusen",
 "05362": "Rhein-Erft-Kreis", "05378": "Rheinisch-Bergischer Kreis", "05382": "Rhein-Sieg-Kreis", "05512": "Bottrop", "05513": "Gelsenkirchen", "05562": "Kreis Recklinghausen", "05911": "Bochum", "05913": "Dortmund",
 "05914": "Hagen", "05915": "Hamm", "05916": "Herne", "05954": "Ennepe-Ruhr-Kreis", "05978": "Kreis Unna"}
rr = {}
for x in load("lk.json"):
    n = RR.get(x["properties"]["AGS"])
    if n: rr.setdefault(n, []).append(clean(shape(x["geometry"])))
assert len(rr) == len(RR)
rr = {n: unary_union(v) for n, v in rr.items()}; rrall = unary_union(list(rr.values())).buffer(.01)
def rivers(f):
    out = ""
    for x in load("ne_10m_rivers_lake_centerlines.geojson") + load("ne_10m_rivers_europe.geojson"):
        if not x["geometry"]: continue
        g = shape(x["geometry"])
        if not g.intersects(rrall): continue
        g = g.intersection(rrall); print("Fluss", x["properties"].get("name"), round(g.length, 2))
        for l in getattr(g, "geoms", [g]):
            if l.geom_type == "LineString": out += "M" + "L".join("%.1f,%.1f" % P(f, *q[:2]) for q in l.coords)
    return {"riv": out}
de["rheinruhr"] = build(rr, .003, .0004, extra=rivers); de.pop("duesseldorf", None)
(OUT / "maps_de.json").write_text(json.dumps(de, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
for t, m in (("jp", jp), ("de", de)):
    for k, v in m.items(): print(t, k, v["W"], v["H"], len(json.dumps(v)) // 1024, "KB", len(v["poly"]))
