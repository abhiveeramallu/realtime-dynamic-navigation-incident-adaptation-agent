"""One Overpass read for the drive network, searchable places and map context."""

from pathlib import Path
from xml.etree import ElementTree as ET

import httpx

from app.config import Settings


def download(settings: Settings, target: Path) -> None:
    w, s, e, n = settings.bbox
    box = f"({s},{w},{n},{e})"
    selectors = [
        "way[highway]",
        "way[natural]",
        "way[landuse]",
        "way[leisure=park]",
        "way[railway=rail]",
        "way[waterway=river]",
        "nwr[place][name]",
        'nwr[amenity~"hospital|university|bus_station|college"][name]',
        "nwr[historic][name]",
        "nwr[railway=station][name]",
    ]
    query = (
        "[out:xml][timeout:90];(" + "".join(f"{sel}{box};" for sel in selectors) + ");(._;>;);out;"
    )
    response = httpx.get(
        settings.overpass_url,
        params={"data": query},
        timeout=125,
        headers={"User-Agent": "ResQRoute/1.0 (Vellore routing research; OSMnx)"},
    )
    response.raise_for_status()
    root = ET.fromstring(response.content)
    if root.tag != "osm" or root.find("remark") is not None or not root.findall("way"):
        raise ValueError(root.findtext("remark") or "Overpass returned no usable OSM ways")
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_bytes(response.content)
