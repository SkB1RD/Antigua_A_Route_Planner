"""Filter raw OSM XML down to OSMnx's standard 'drive' network, then write a smaller .osm."""
import re
import xml.etree.ElementTree as ET

SRC, DST = "antigua.osm", "antigua_drive.osm"

# Same rules as OSMnx's default network_type="drive" filter
EXCL_HIGHWAY = set("abandoned bridleway bus_guideway construction corridor cycleway elevator escalator "
                   "footway no path pedestrian planned platform proposed raceway razed steps track".split())
EXCL_SERVICE = set("alley driveway emergency_access parking parking_aisle private".split())

def drivable(tags):
    hw = tags.get("highway")
    if hw is None or hw in EXCL_HIGHWAY: return False
    if tags.get("area") == "yes": return False
    if tags.get("motor_vehicle") == "no" or tags.get("motorcar") == "no": return False
    if tags.get("service") in EXCL_SERVICE: return False
    return True

# Pass 1: choose ways, collect node refs
keep_ways, keep_nodes = set(), set()
total_ways = 0
for ev, el in ET.iterparse(SRC, events=("end",)):
    if el.tag == "way":
        total_ways += 1
        tags = {t.get("k"): t.get("v") for t in el.findall("tag")}
        if drivable(tags):
            keep_ways.add(el.get("id"))
            keep_nodes.update(nd.get("ref") for nd in el.findall("nd"))
    if el.tag in ("way", "relation", "node"):
        el.clear()
print(f"ways: {total_ways} total -> {len(keep_ways)} drivable; nodes needed: {len(keep_nodes)}")

# Pass 2: write the filtered file
with open(DST, "w", encoding="utf-8") as out:
    out.write("<?xml version='1.0' encoding='UTF-8'?>\n<osm version=\"0.6\">\n")
    for ev, el in ET.iterparse(SRC, events=("end",)):
        if el.tag == "node" and el.get("id") in keep_nodes:
            out.write(ET.tostring(el, encoding="unicode"))
        elif el.tag == "way" and el.get("id") in keep_ways:
            out.write(ET.tostring(el, encoding="unicode"))
        if el.tag in ("way", "relation", "node"):
            el.clear()
    out.write("</osm>\n")
print("wrote", DST)
