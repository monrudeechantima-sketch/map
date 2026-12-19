#!/usr/bin/env python3
"""เตรียมข้อมูลสำหรับแผนที่: GeoJSON (ที่ ogr2ogr สร้าง) -> plots.json + tiles.geojson

plots.json    ข้อมูลรายแปลง (ชื่อชาวไร่ โควตา เขต พื้นที่ สถานะ) ใช้กับระบบค้นหาและรายงาน
tiles.geojson รูปร่างพร้อมรหัสแปลง (pid) และ gridcode ใช้แปลงเป็น PMTiles ต่อ

สถานะรายแปลงคำนวณจากสัดส่วนพื้นที่ที่ NDVI ต่ำ (gridcode ใน --cut-codes):
  >= 80% = ตัดแล้ว, <= 20% = ยังไม่ตัด, ที่เหลือ = ตัดบางส่วน (ปรับได้ด้วย --hi / --lo)
"""
import argparse
import datetime
import json
import math
import sys


def ring_area(ring, k):
    s = 0.0
    n = len(ring)
    for i in range(n - 1):
        x1, y1 = ring[i][0] * k, ring[i][1] * 110540.0
        x2, y2 = ring[i + 1][0] * k, ring[i + 1][1] * 110540.0
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def geom_stats(geom):
    """คืนค่า (พื้นที่ตารางเมตรโดยประมาณ, bbox)"""
    polys = []
    if geom["type"] == "Polygon":
        polys = [geom["coordinates"]]
    elif geom["type"] == "MultiPolygon":
        polys = geom["coordinates"]
    else:
        return 0.0, None
    area = 0.0
    bb = [180.0, 90.0, -180.0, -90.0]
    for poly in polys:
        if not poly or not poly[0]:
            continue
        lat0 = poly[0][0][1]
        k = 111320.0 * math.cos(math.radians(lat0))
        a = ring_area(poly[0], k) - sum(ring_area(h, k) for h in poly[1:])
        area += max(a, 0.0)
        for x, y in poly[0]:
            bb[0] = min(bb[0], x); bb[1] = min(bb[1], y)
            bb[2] = max(bb[2], x); bb[3] = max(bb[3], y)
    return area, bb


def clean(v):
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        v = int(v)
    return str(v).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="GeoJSON จาก ogr2ogr (หนึ่งแปลงต่อหนึ่งบรรทัด)")
    ap.add_argument("--id", required=True, help="ชื่อคอลัมน์รหัสแปลง")
    ap.add_argument("--quota", default="")
    ap.add_argument("--zone", default="")
    ap.add_argument("--farmer", default="")
    ap.add_argument("--grid", default="gridcode")
    ap.add_argument("--cut-codes", default="1", help="gridcode ที่ถือว่า NDVI ต่ำ/ตัดแล้ว (คั่นด้วยจุลภาค)")
    ap.add_argument("--hi", type=float, default=80.0)
    ap.add_argument("--lo", type=float, default=20.0)
    ap.add_argument("--out-dir", default=".")
    a = ap.parse_args()

    cut_codes = {c.strip() for c in a.cut_codes.split(",") if c.strip()}
    plots = {}
    n_feat = n_skip = 0

    tiles_path = a.out_dir.rstrip("/") + "/tiles.geojson"
    with open(a.src, encoding="utf-8") as f, open(tiles_path, "w", encoding="utf-8") as tf:
        for line in f:
            s = line.strip().rstrip(",")
            if '"Feature"' not in s[:40]:
                continue
            try:
                feat = json.loads(s)
            except ValueError:
                continue
            props = feat.get("properties") or {}
            geom = feat.get("geometry")
            pid = clean(props.get(a.id))
            if not geom or not pid:
                n_skip += 1
                continue
            n_feat += 1
            area, bb = geom_stats(geom)
            g = clean(props.get(a.grid))
            r = plots.get(pid)
            if r is None:
                r = plots[pid] = {"id": pid, "farmer": "", "quota": "", "zone": "",
                                  "m2": 0.0, "cut_m2": 0.0, "bbox": [180.0, 90.0, -180.0, -90.0]}
            for key, col in (("farmer", a.farmer), ("quota", a.quota), ("zone", a.zone)):
                if col and not r[key]:
                    r[key] = clean(props.get(col))
            r["m2"] += area
            if g in cut_codes:
                r["cut_m2"] += area
            if bb:
                b = r["bbox"]
                b[0] = min(b[0], bb[0]); b[1] = min(b[1], bb[1])
                b[2] = max(b[2], bb[2]); b[3] = max(b[3], bb[3])
            out = {"type": "Feature", "properties": {"pid": pid, "gridcode": g}, "geometry": geom}
            tf.write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")

    if not plots:
        sys.exit("ไม่พบแปลงที่มีรหัสแปลงในคอลัมน์ '%s' ตรวจชื่อคอลัมน์อีกครั้ง" % a.id)

    recs = []
    for pid in sorted(plots):
        r = plots[pid]
        p = 100.0 * r["cut_m2"] / r["m2"] if r["m2"] > 0 else 0.0
        status = "cut" if p >= a.hi else ("unc" if p <= a.lo else "part")
        recs.append({
            "id": pid, "farmer": r["farmer"], "quota": r["quota"], "zone": r["zone"],
            "area": round(r["m2"] / 1600.0, 2), "cutPct": round(p, 1), "status": status,
            "bbox": [round(v, 5) for v in r["bbox"]],
        })
    meta = {"updated": datetime.date.today().strftime("%d/%m/") + str(datetime.date.today().year + 543),
            "rule": "ตัดแล้ว >= %g%%, ยังไม่ตัด <= %g%% ของพื้นที่ NDVI ต่ำ" % (a.hi, a.lo)}
    with open(a.out_dir.rstrip("/") + "/plots.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "plots": recs}, f, ensure_ascii=False, separators=(",", ":"))

    cnt = {}
    for r in recs:
        cnt[r["status"]] = cnt.get(r["status"], 0) + 1
    print("อ่านรูปร่างได้ %d รูป (ข้าม %d ที่ไม่มีรหัสแปลง)" % (n_feat, n_skip))
    print("จำนวนแปลง %d | ตัดแล้ว %d | ตัดบางส่วน %d | ยังไม่ตัด %d" %
          (len(recs), cnt.get("cut", 0), cnt.get("part", 0), cnt.get("unc", 0)))
    print("พื้นที่รวมโดยประมาณ %.0f ไร่" % sum(r["area"] for r in recs))
    if a.farmer and not any(r["farmer"] for r in recs):
        print("คำเตือน: คอลัมน์ชาวไร่ '%s' ไม่มีข้อมูลเลย ตรวจชื่อคอลัมน์" % a.farmer)


if __name__ == "__main__":
    main()
