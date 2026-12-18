"""เซิร์ฟเวอร์ทดสอบในเครื่อง (รองรับ Range requests ที่ PMTiles ต้องใช้)
วิธีใช้: ดับเบิลคลิก หรือรัน  python serve.py  ในโฟลเดอร์ที่มี index.html และ cane.pmtiles
แล้วเปิด http://localhost:8000
"""
import os
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class RangeHandler(SimpleHTTPRequestHandler):
    _remaining = None

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def send_head(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not rng or not os.path.isfile(path):
            return super().send_head()
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return super().send_head()
        size = os.path.getsize(path)
        if m.group(1) == "":
            start = max(size - int(m.group(2)), 0)
            end = size - 1
        else:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start > end:
            self.send_error(416, "Requested Range Not Satisfiable")
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        rem = self._remaining
        if rem is None:
            return super().copyfile(source, outputfile)
        try:
            while rem > 0:
                buf = source.read(min(65536, rem))
                if not buf:
                    break
                outputfile.write(buf)
                rem -= len(buf)
        finally:
            self._remaining = None

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"เปิดเบราว์เซอร์ที่ http://localhost:{port}  (กด Ctrl+C เพื่อหยุด)")
    try:
        ThreadingHTTPServer(("", port), RangeHandler).serve_forever()
    except KeyboardInterrupt:
        pass
