"""
Download REAL storm-water drains, canals and streams for Bengaluru from OpenStreetMap.

    python src/fetch_drainage_osm.py          (needs internet; standard library only)

Writes data/raw/osm_drainage.csv  (way_id, waterway, name, seq, lat, lon), one row per vertex.
Then rebuild the dataset and retrain:

    python src/build_dataset.py     # uses data/raw/osm_drainage.csv instead of the simulated network
    python src/train.py

OSM gives real drain GEOMETRY. Width, depth, silt and encroachment are not in OSM, so typical
values for each drain type are still estimated (see drainage_data._attributes). If you get BBMP's
SWD survey, save it as data/raw/drain_segments.csv in the same format as
data/drainage/drain_segments.csv and it will be used instead.
"""
import csv
import json
import os
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "osm_drainage.csv")
BBOX = (12.82, 77.44, 13.15, 77.80)            # south, west, north, east (same as the model grid)
SERVERS = ["https://overpass-api.de/api/interpreter",
           "https://overpass.kumi.systems/api/interpreter"]
QUERY = f"""
[out:json][timeout:180];
(
  way["waterway"~"^(drain|canal|ditch|stream|river)$"]({BBOX[0]},{BBOX[1]},{BBOX[2]},{BBOX[3]});
);
out geom;
"""


def fetch():
    data = urllib.parse.urlencode({"data": QUERY}).encode()
    last = None
    for url in SERVERS:
        try:
            print(f"querying {url} ...", flush=True)
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "NIRVANA-flood-model/1.0"})
            with urllib.request.urlopen(req, timeout=240) as r:
                return json.load(r)
        except Exception as e:        # try the next mirror
            last = e
            print(f"  failed: {e}")
    sys.exit(f"Could not reach Overpass API ({last}). Check your internet connection and retry.")


def main():
    res = fetch()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    n_ways = n_pts = 0
    counts = {}
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["way_id", "waterway", "name", "seq", "lat", "lon"])
        for el in res.get("elements", []):
            if el.get("type") != "way" or "geometry" not in el:
                continue
            tags = el.get("tags", {})
            ww = tags.get("waterway", "")
            counts[ww] = counts.get(ww, 0) + 1
            for i, pt in enumerate(el["geometry"]):
                w.writerow([el["id"], ww, tags.get("name", ""), i, pt["lat"], pt["lon"]])
                n_pts += 1
            n_ways += 1
    print(f"saved {n_ways} waterways ({n_pts} points) -> {OUT}")
    print("by type:", counts)
    print("next:  python src/build_dataset.py  &&  python src/train.py")


if __name__ == "__main__":
    main()
