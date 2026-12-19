"""Build the map data files for the calculator from the two Housing Connect CSVs.

Usage: python3 build_data.py <by_building.csv> <by_lottery.csv> <community_districts.geojson> <out_dir>
Writes <out_dir>/index.json, <out_dir>/lotteries-<year>.json (one per lottery start year)
and <out_dir>/districts.json.

Needs pandas. The boundary file is NYC Planning's community districts as GeoJSON, e.g.
https://github.com/dwillis/nyc-maps/blob/master/community_districts.geojson
"""
import json, math, sys
import pandas as pd

bldg_csv, lot_csv, cd_geojson, out = sys.argv[1:5]

b = pd.read_csv(bldg_csv); b.columns = b.columns.str.strip()
l = pd.read_csv(lot_csv);  l.columns = l.columns.str.strip()

SIZE_B = ["Unit Distribution - Studio", "Unit Distribution - 1 Bedroom", "Unit Distribution - 2 Bedrooms",
          "Unit Distribution - 3 Bedrooms", "Unit Distribution - 4 Bedrooms+"]
SIZE_L = ["Unit Distribution - Studio", "Unit Distribution - 1 Bedroom", "Unit Distribution - 2 Bedrooms",
          "Unit Distribution - 3 Bedrooms", "Unit Distribution - 4 Bedroom+"]
AMI = ["Applied Income AMI Category - Extremely Low Income", "Applied Income AMI Category - Very Low Income",
       "Applied Income AMI Category - Low Income", "Applied Income AMI Category - Moderate Income",
       "Applied Income AMI Category - Middle Income", "Applied Income AMI Category - Above Middle Income"]
TYPES = ["Rental", "Owner"]
STATUSES = ["Active", "Closed", "Tenant Selection", "All Units Filled"]
BORO = {"MN": "Manhattan", "BX": "Bronx", "BK": "Brooklyn", "QN": "Queens", "SI": "Staten Island"}

num = lambda s: pd.to_numeric(s, errors="coerce")
l["lat"], l["lon"], l["cb"] = num(l["Latitude"]), num(l["Longitude"]), num(l["Community Board"])
l["start"] = pd.to_datetime(l["Lottery Start Date"], format="%m/%d/%Y")
l["end"] = pd.to_datetime(l["Lottery End Date"], format="%m/%d/%Y", errors="coerce")
lot = l.set_index("Lottery ID")

# Lotteries in the lottery file with no building rows: treat the lottery itself as one building.
missing = l[~l["Lottery ID"].isin(b["Lottery ID"])].copy()
extra = pd.DataFrame({
    "Lottery ID": missing["Lottery ID"], "Unit Count": missing["Unit Count"],
    "House Number": "", "Street Name": "", "Borough": missing["Borough"],
    "Latitude": missing["lat"], "Longitude": missing["lon"], "Community Board": missing["cb"],
    **{sb: missing[sl] for sb, sl in zip(SIZE_B, SIZE_L)}, **{a: missing[a] for a in AMI}})
b = pd.concat([b, extra], ignore_index=True)

# Fill missing building coordinates / community board from the lottery record, then from sibling buildings.
for i in b.index[b["Latitude"].isna() | b["Community Board"].isna()]:
    r = lot.loc[b.at[i, "Lottery ID"]]
    if pd.isna(b.at[i, "Community Board"]): b.at[i, "Community Board"] = r["cb"]
    if pd.isna(b.at[i, "Latitude"]) and not pd.isna(r["lat"]):
        b.at[i, "Latitude"], b.at[i, "Longitude"] = r["lat"], r["lon"]
for i in b.index[b["Latitude"].isna()]:
    sib = b[(b["Lottery ID"] == b.at[i, "Lottery ID"]) & b["Latitude"].notna()]
    if len(sib): b.at[i, "Latitude"], b.at[i, "Longitude"] = sib["Latitude"].mean(), sib["Longitude"].mean()

# ---- projection: simple equirectangular, scaled so NYC is 1000 units wide ----
LAT0 = 40.70
KX = math.cos(math.radians(LAT0))
g = json.load(open(cd_geojson))
lons = [p[0] for f in g["features"] for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]) for ring in poly for p in ring]
lats = [p[1] for f in g["features"] for poly in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]) for ring in poly for p in ring]
minx, maxx = min(lons) * KX, max(lons) * KX
miny, maxy = min(lats), max(lats)
S = 1000 / (maxx - minx)
W, H = 1000, round((maxy - miny) * S)
proj = lambda lon, lat: ((lon * KX - minx) * S, (maxy - lat) * S)

def simplify(pts, tol):
    """Douglas-Peucker."""
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1; d2 = dx * dx + dy * dy
    best, idx = -1, 0
    for k in range(1, len(pts) - 1):
        px, py = pts[k]
        if d2 == 0: dist = math.hypot(px - x1, py - y1)
        else: dist = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / math.sqrt(d2)
        if dist > best: best, idx = dist, k
    if best <= tol: return [pts[0], pts[-1]]
    return simplify(pts[: idx + 1], tol)[:-1] + simplify(pts[idx:], tol)

def ring_area_centroid(r):
    a = cx = cy = 0
    for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
        c = x0 * y1 - x1 * y0; a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    a /= 2
    return (abs(a), (cx / (6 * a), cy / (6 * a))) if a else (0, r[0])

def inside(pt, ring):
    x, y = pt; c = False
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0: c = not c
    return c

districts = []
for f in g["features"]:
    cd = int(f["properties"]["BoroCD"])
    polys = f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiPolygon" else [f["geometry"]["coordinates"]]
    d, best = [], (0, None, None)
    for poly in polys:
        for ri, ring in enumerate(poly):
            pr = [proj(x, y) for x, y in ring]
            sr = simplify(pr, 0.5)
            if len(sr) < 4: continue
            d.append("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in sr[:-1]) + "Z")
            if ri == 0:
                a, c = ring_area_centroid(pr[:-1])
                if a > best[0]: best = (a, c, pr[:-1])
    if not d: continue
    districts.append({"cd": cd, "real": cd % 100 <= 18, "d": "".join(d), "c": best[1], "ring": best[2]})

bx = b.dropna(subset=["Latitude"]).copy()
# Use the building-weighted centre when the polygon centroid falls outside the shape (odd shapes).
for dd in districts:
    if not inside(dd["c"], dd["ring"]):
        pts = bx[bx["Community Board"] == dd["cd"]]
        if len(pts):
            xs, ys = zip(*[proj(r.Longitude, r.Latitude) for r in pts.itertuples()])
            dd["c"] = (sum(xs) / len(xs), sum(ys) / len(ys))
    dd["c"] = [round(dd["c"][0], 1), round(dd["c"][1], 1)]
    del dd["ring"]

# Borough view boxes from district extents.
boxes = {}
for dd in districts:
    if not dd["real"]: continue
    nums = [float(v) for v in dd["d"].replace("M", " ").replace("L", " ").replace("Z", " ").replace(",", " ").split()]
    xs, ys = nums[0::2], nums[1::2]
    k = str(dd["cd"] // 100)
    x0, y0, x1, y1 = boxes.get(k, [1e9, 1e9, -1e9, -1e9])
    boxes[k] = [min(x0, min(xs)), min(y0, min(ys)), max(x1, max(xs)), max(y1, max(ys))]
boxes = {k: [round(v, 1) for v in box] for k, box in boxes.items()}

# ---- lotteries and buildings ----
lot_ids = sorted(b["Lottery ID"].unique())
lot_index = {lid: i for i, lid in enumerate(lot_ids)}
lotteries = []
for lid in lot_ids:
    r = lot.loc[lid]
    lotteries.append([int(lid), str(r["Lottery Name"]).strip(), int(r["start"].year), r["start"].strftime("%Y-%m-%d"),
                      TYPES.index(r["Development Type"]), STATUSES.index(r["Lottery Status"].strip())])

buildings = []
for r in b.itertuples(index=False):
    row = dict(zip(b.columns, r))
    sizes = [int(0 if pd.isna(row[c]) else row[c]) for c in SIZE_B]
    ami = [int(0 if pd.isna(row[c]) else row[c]) for c in AMI]
    if pd.isna(row["Latitude"]): x = y = None
    else: x, y = (round(v, 1) for v in proj(row["Longitude"], row["Latitude"]))
    addr = f'{str(row["House Number"]).strip()} {str(row["Street Name"]).strip()}'.strip().title()
    cb = None if pd.isna(row["Community Board"]) else int(row["Community Board"])
    buildings.append([lot_index[row["Lottery ID"]], x, y, cb, addr, int(row["Unit Count"]), sizes, ami])

# One file per lottery start year keeps each file small and means a new export
# usually only changes the current year's file. Buildings reference lotteries by Lottery ID.
years = sorted({lot_row[2] for lot_row in lotteries})
for y in years:
    ls = [r for r in lotteries if r[2] == y]
    ids = {r[0] for r in ls}
    bs = [[lotteries[bb[0]][0]] + bb[1:] for bb in buildings if lotteries[bb[0]][0] in ids]
    with open(f"{out}/lotteries-{y}.json", "w") as fh:
        fh.write('{"lotteries":[\n' + ",\n".join(json.dumps(r, separators=(",", ":")) for r in ls) +
                 '\n],"buildings":[\n' + ",\n".join(json.dumps(r, separators=(",", ":")) for r in bs) + "\n]}\n")

meta = {
    "source": "NYC HPD, Advertised Lotteries on Housing Connect (By Building and By Lottery)",
    "years": years,
    "fields": {
        "lotteries": ["lotteryId", "name", "startYear", "startDate", "typeIndex", "statusIndex"],
        "buildings": ["lotteryId", "x", "y", "communityDistrict", "address", "units",
                      "unitsBySize[studio,1br,2br,3br,4br+]", "unitsByIncome[eli,vli,li,mod,mid,aboveMid]"],
    },
    "types": TYPES, "statuses": STATUSES, "boroughs": BORO,
}
json.dump(meta, open(f"{out}/index.json", "w"), indent=1)
json.dump({"width": W, "height": H, "boxes": boxes,
           "districts": [{k: v for k, v in dd.items()} for dd in districts],
           "source": "NYC Department of City Planning community district boundaries (via github.com/dwillis/nyc-maps)"},
          open(f"{out}/districts.json", "w"), separators=(",", ":"))

placed = sum(1 for x in buildings if x[1] is not None)
print(f"lotteries {len(lotteries)}  buildings {len(buildings)} (placed {placed})  units {sum(x[5] for x in buildings)}")
print(f"districts {len(districts)}  map {W}x{H}  boxes {boxes}")
print("units without a map point:", sum(x[5] for x in buildings if x[1] is None),
      " without CD:", sum(x[5] for x in buildings if x[3] is None))
