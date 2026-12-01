"""Downloads the pharmacies OpenStreetMap knows in Lebanon, once, for the real-world run:
python -m dawalink.evals.realworld.fetch_pharmacies

One question to OpenStreetMap's public query service (Overpass), as `ops.fetch_osm_places`
does for the towns: nothing about DawaLink or a client is sent. The answer goes to
`backend/data/osm/pharmacies.json`, which git ignores (BLD-D15): a real pharmacy's name is
used in the local run only, and the saved results call it "Pharmacy A" to "Pharmacy J".
"""

import json
import time
from pathlib import Path

import httpx

from dawalink.ops.fetch_osm_places import OVERPASS_URL, USER_AGENT

OUT = Path(__file__).resolve().parents[4] / "data" / "osm" / "pharmacies.json"
QUERY = """
[out:json][timeout:120];
area["ISO3166-1"="LB"][admin_level=2]->.lebanon;
(
  node["amenity"="pharmacy"]["name"](area.lebanon);
  way["amenity"="pharmacy"]["name"](area.lebanon);
);
out center tags;
"""


# The main server is often busy (502, 504); a public mirror answers the same question.
SERVERS = (OVERPASS_URL, "https://overpass.kumi.systems/api/interpreter")


def _ask() -> httpx.Response:
    last: Exception | None = None
    for _ in range(3):
        for server in SERVERS:
            try:
                response = httpx.post(
                    server, data={"data": QUERY}, headers={"User-Agent": USER_AGENT}, timeout=180
                )
                response.raise_for_status()
                return response
            except httpx.HTTPError as error:
                last = error
                time.sleep(5)
    raise RuntimeError(f"OpenStreetMap's query service did not answer: {last}")


def main() -> None:
    response = _ask()
    found = []
    for element in response.json()["elements"]:
        tags = element.get("tags", {})
        lat = element.get("lat") or element.get("center", {}).get("lat")
        lon = element.get("lon") or element.get("center", {}).get("lon")
        if lat is None or lon is None:
            continue
        found.append(
            {
                "osm": f"{element['type']}/{element['id']}",
                "name": tags.get("name:en") or tags.get("name"),
                "name_local": tags.get("name"),
                "street": tags.get("addr:street"),
                "city": tags.get("addr:city"),
                "lat": round(float(lat), 6),
                "lon": round(float(lon), 6),
            }
        )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(found)} pharmacies saved in {OUT}")


if __name__ == "__main__":
    main()
