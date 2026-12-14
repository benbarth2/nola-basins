#!/usr/bin/env python3
"""
Download every catch basin from the City of New Orleans GIS server.

Source: the city's catch basin layer (the one behind the Adopt-a-Catch-Basin map)
  https://gis.nola.gov/arcgis/rest/services/apps/CatchBasins/MapServer/0

The server hands out at most 1,000 basins per request, so this pages through
the whole layer and saves two files:

  catch_basins.csv      one row per basin: id, lat, lon, status, dates, nickname
  catch_basins.geojson  the same thing as map points (opens in QGIS, geojson.io,
                        Google My Maps, Felt, etc.)

Uses only Python's standard library, so there's nothing to install.

Usage:
  python3 pull_catch_basins.py                      # whole city (~68,000 basins)
  python3 pull_catch_basins.py --near 29.9594,-90.1101 --meters 150
                                                    # just basins near one spot
"""

import argparse
import csv
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

LAYER = "https://gis.nola.gov/arcgis/rest/services/apps/CatchBasins/MapServer/0/query"
PAGE = 1000  # the server's per-request limit
DATE_FIELDS = ["Adopteddate", "Laststatusupdate", "Lastcleaneddate", "ReportedWorking"]


def get(params, tries=4):
    url = LAYER + "?" + urllib.parse.urlencode(params)
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "catch-basin-pull/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            if "error" in data:
                raise RuntimeError(data["error"])
            return data
        except Exception as e:
            if attempt == tries - 1:
                raise
            wait = 2 ** attempt
            print(f"  request failed ({e}); retrying in {wait}s")
            time.sleep(wait)


def to_date(ms):
    # ArcGIS dates are milliseconds since 1970 (UTC)
    if ms is None:
        return ""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--near", help="lat,lon to search around, e.g. 29.9594,-90.1101")
    ap.add_argument("--meters", type=float, default=200, help="radius for --near (default 200)")
    ap.add_argument("--out", default="catch_basins", help="output file name without extension")
    args = ap.parse_args()

    base = {
        "where": "1=1",
        "outFields": "*",
        "outSR": 4326,  # plain latitude/longitude
        "orderByFields": "OBJECTID",
        "f": "json",
    }
    if args.near:
        lat, lon = (float(x) for x in args.near.split(","))
        base.update(
            geometry=f"{lon},{lat}",
            geometryType="esriGeometryPoint",
            inSR=4326,
            distance=args.meters,
            units="esriSRUnit_Meter",
        )

    total = get({**{k: v for k, v in base.items() if k not in ("outFields", "orderByFields", "outSR")},
                 "returnCountOnly": "true"})["count"]
    print(f"{total:,} basins to download")

    rows, offset = [], 0
    while True:
        data = get({**base, "resultOffset": offset, "resultRecordCount": PAGE})
        feats = data.get("features", [])
        for f in feats:
            a, g = f["attributes"], f.get("geometry") or {}
            rows.append({
                "gis_id": a.get("GIS_ID") or "",
                "lat": round(g["y"], 6) if "y" in g else "",
                "lon": round(g["x"], 6) if "x" in g else "",
                "status": a.get("Assetstatus") or "",
                "adopted": to_date(a.get("Adopteddate")),
                "last_cleaned": to_date(a.get("Lastcleaneddate")),
                "last_status_update": to_date(a.get("Laststatusupdate")),
                "reported_working": to_date(a.get("ReportedWorking")),
                "nickname": (a.get("Nickname") or "").strip(),
                "objectid": a.get("OBJECTID"),
            })
        offset += len(feats)
        print(f"  {offset:,} / {total:,}")
        if not feats or offset >= total:
            break
        time.sleep(0.3)  # be polite to the city's server

    fields = list(rows[0].keys()) if rows else ["gis_id", "lat", "lon"]
    with open(args.out + ".csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    geo = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature",
             "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
             "properties": {k: v for k, v in r.items() if k not in ("lat", "lon")}}
            for r in rows if r["lat"] != ""
        ],
    }
    with open(args.out + ".geojson", "w", encoding="utf-8") as fh:
        json.dump(geo, fh)

    print(f"Saved {len(rows):,} basins to {args.out}.csv and {args.out}.geojson")


if __name__ == "__main__":
    main()
