#!/bin/bash
# แปลง GeoJSON -> PMTiles  (รันใน Ubuntu/WSL)
# วิธีใช้:  bash convert.sh
#   หรือ:  bash convert.sh /mnt/c/Users/monrudee.c/Desktop/NDVI131269.json
set -e

SRC="${1:-/mnt/c/Users/monrudee.c/Desktop/NDVI131269.json}"
OUT_DIR="/mnt/c/Users/monrudee.c/Desktop/map"

if [ ! -f "$SRC" ]; then
  echo "ไม่พบไฟล์: $SRC"
  echo "ระบุ path เอง เช่น: bash convert.sh /mnt/c/Users/ชื่อคุณ/Desktop/ไฟล์.json"
  exit 1
fi

echo "== 1) ตรวจโครงสร้างไฟล์ =="
head -c 1200 "$SRC"; echo; echo "..."
if ! head -c 300 "$SRC" | grep -q "FeatureCollection"; then
  echo "คำเตือน: ไฟล์อาจไม่ใช่ GeoJSON แบบ FeatureCollection (ส่งข้อความด้านบนมาให้ผมดูได้)"
fi

echo "== 2) ตรวจ/ติดตั้ง tippecanoe =="
if ! command -v tippecanoe >/dev/null 2>&1; then
  sudo apt update
  sudo apt install -y build-essential libsqlite3-dev zlib1g-dev git
  cd ~
  rm -rf tippecanoe
  git clone https://github.com/felt/tippecanoe.git
  cd tippecanoe
  make -j"$(nproc)"
  sudo make install
  cd ~
fi
tippecanoe --version || true

echo "== 3) แปลงเป็น PMTiles (ไฟล์ใหญ่ อาจใช้เวลาหลายนาที) =="
cd ~
tippecanoe -o cane.pmtiles -l plots -Z6 -z16 \
  --drop-densest-as-needed --coalesce-densest-as-needed \
  --extend-zooms-if-still-dropping -f "$SRC"

echo "== 4) คัดลอกไปที่ $OUT_DIR =="
mkdir -p "$OUT_DIR"
cp cane.pmtiles "$OUT_DIR/"
ls -lh "$OUT_DIR/cane.pmtiles"

SIZE=$(stat -c%s "$OUT_DIR/cane.pmtiles")
if [ "$SIZE" -gt 100000000 ]; then
  echo "คำเตือน: ไฟล์เกิน 100 MB อัปขึ้น GitHub ไม่ได้ ให้แก้ -z16 เป็น -z14 ในสคริปต์แล้วรันใหม่"
fi
echo "เสร็จแล้ว: วาง index.html และ serve.py ไว้โฟลเดอร์เดียวกับ cane.pmtiles แล้วรัน serve.py"
