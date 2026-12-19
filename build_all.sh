#!/bin/bash
# สร้างข้อมูลแผนที่ใหม่ทั้งชุด: cane.pmtiles + plots.json  (รันใน Ubuntu/WSL)
# วิธีใช้: bash build_all.sh      (ต้องวางไฟล์นี้คู่กับ prepare.py ที่ Desktop)
set -e

# ===== แก้ 5 บรรทัดนี้ให้ตรงกับชื่อคอลัมน์ในข้อมูลของคุณ =====
SRC="/mnt/c/Users/monrudee.c/Desktop/NDVI131269.json"
OUT="/mnt/c/Users/monrudee.c/Desktop/map"
F_ID=""        # รหัสแปลง (จำเป็น)
F_QUOTA=""     # โควตา
F_ZONE=""      # เขต
F_FARMER=""    # ชื่อชาวไร่
GRID="gridcode"
# =========================================================

if [ -z "$F_ID" ]; then
  echo "ยังไม่ได้ตั้ง F_ID (ชื่อคอลัมน์รหัสแปลง) เปิดไฟล์นี้แล้วแก้ที่ต้นไฟล์"
  exit 1
fi
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HOME/cane_build"
mkdir -p "$WORK" "$OUT"

SEL="$GRID,$F_ID"
for f in "$F_QUOTA" "$F_ZONE" "$F_FARMER"; do
  [ -n "$f" ] && SEL="$SEL,$f"
done

echo "== 1) แยกเฉพาะคอลัมน์ที่ใช้ แล้วแปลงเป็น GeoJSON =="
rm -f "$WORK/slim.geojson"
ogr2ogr -f GeoJSON -t_srs EPSG:4326 -select "$SEL" "$WORK/slim.geojson" "$SRC"

echo "== 2) สร้าง plots.json และ tiles.geojson =="
python3 "$HERE/prepare.py" "$WORK/slim.geojson" --id "$F_ID" --quota "$F_QUOTA" --zone "$F_ZONE" \
  --farmer "$F_FARMER" --grid "$GRID" --out-dir "$WORK"

echo "== 3) แปลงเป็น PMTiles (ใช้เวลาหลายนาที) =="
tippecanoe -o "$WORK/cane.pmtiles" -l plots -Z6 -z16 \
  --drop-densest-as-needed --coalesce-densest-as-needed \
  --extend-zooms-if-still-dropping -f "$WORK/tiles.geojson"

echo "== 4) คัดลอกไปที่ $OUT =="
cp "$WORK/cane.pmtiles" "$WORK/plots.json" "$OUT/"
ls -lh "$OUT/cane.pmtiles" "$OUT/plots.json"
echo "เสร็จแล้ว: เปิด GitHub Desktop แล้ว Commit และ Push"
