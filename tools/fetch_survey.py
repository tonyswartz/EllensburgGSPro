#!/usr/bin/env python3
"""Download the public survey data for Ellensburg Golf Club: lidar and aerial photos.

Needs the pdal and gdal command line tools, and nothing else. Only the course
area is read, so it takes about a minute and about 350 MB instead of whole tiles.

    python3 tools/fetch_survey.py [--out survey]

Everything lands in EPSG:26910 (NAD83 / UTM 10N, metres). Heights are NAVD88 metres.
Sources and licences are in data/SOURCES.md. The output folder is not in git.
"""
import argparse
import concurrent.futures as cf
import json
import math
import os
import re
import subprocess
import urllib.request

WEST, SOUTH, EAST, NORTH = -120.6310, 47.0142, -120.6168, 47.0263
PHOTO_BOX = ("-120.640", "47.0290", "-120.612", "47.012")  # west, north, east, south: the whole 1400 m square
LIDAR = ["WA_EasternCascades_1_2019", "WA_KittitasCounty_2011"]
PHOTO_YEARS = ("2017", "2019", "2021", "2023")


def web_mercator(lon, lat):
    r = 20037508.34
    return lon * r / 180, math.log(math.tan((90 + lat) * math.pi / 360)) / math.pi * r


def lidar(name, out):
    x0, y0 = web_mercator(WEST, SOUTH)
    x1, y1 = web_mercator(EAST, NORTH)
    target = os.path.join(out, f"lidar_{name}.laz")
    steps = [
        {"type": "readers.ept", "requests": 12, "bounds": f"([{x0},{x1}],[{y0},{y1}])",
         "filename": f"https://s3-us-west-2.amazonaws.com/usgs-lidar-public/{name}/ept.json"},
        {"type": "filters.reprojection", "out_srs": "EPSG:26910"},
        {"type": "writers.las", "filename": target, "compression": "laszip", "minor_version": 4,
         "dataformat_id": 6, "scale_x": 0.001, "scale_y": 0.001, "scale_z": 0.001,
         "offset_x": "auto", "offset_y": "auto", "offset_z": "auto"},
    ]
    r = subprocess.run(["pdal", "pipeline", "--stdin"], input=json.dumps(steps), text=True, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"{name}: {r.stderr[-300:]}")
    return target


def photos():
    body = json.dumps({"collections": ["naip"], "bbox": [float(PHOTO_BOX[i]) for i in (0, 3, 2, 1)], "limit": 100}).encode()
    req = urllib.request.Request("https://planetarycomputer.microsoft.com/api/stac/v1/search", body,
                                 {"Content-Type": "application/json"})
    items = json.load(urllib.request.urlopen(req, timeout=60))["features"]
    print("photo years available:", sorted({i["properties"]["datetime"][:4] for i in items}))
    return [i for i in items if i["properties"]["datetime"][:4] in PHOTO_YEARS]


def photo(item, token, out):
    parts = item["id"].split("_")
    target = os.path.join(out, f"naip_{item['properties']['datetime'][:10]}_{parts[2]}_{parts[3]}.tif")
    r = subprocess.run(["gdal_translate", "-q", "-projwin_srs", "EPSG:4326", "-projwin", *PHOTO_BOX,
                        f"/vsicurl/{item['assets']['image']['href']}?{token}", target], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(re.sub(r"\?\S*", "", r.stderr)[-300:])
    return target


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--out", default="survey")
    out = a.parse_args().out
    os.makedirs(out, exist_ok=True)
    token = json.load(urllib.request.urlopen("https://planetarycomputer.microsoft.com/api/sas/v1/token/naip", timeout=60))["token"]
    with cf.ThreadPoolExecutor(10) as pool:
        jobs = [pool.submit(lidar, n, out) for n in LIDAR] + [pool.submit(photo, i, token, out) for i in photos()]
        for job in cf.as_completed(jobs):
            path = job.result()
            print(f"{os.path.getsize(path) / 1e6:7.1f} MB  {path}")


if __name__ == "__main__":
    main()
