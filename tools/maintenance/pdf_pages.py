"""Count pages of a PDF with the standard library only (inflates object streams, reads the page-tree /Count)."""
import re
import sys
import zlib
from pathlib import Path

data = Path(sys.argv[1]).read_bytes()
text = data.decode("latin-1")
counts = [int(m.group(1)) for m in re.finditer(r"/Type\s*/Pages[^>]*?/Count\s+(\d+)", text)]
counts += [int(m.group(1)) for m in re.finditer(r"/Count\s+(\d+)[^>]*?/Type\s*/Pages", text)]
page_objs = len(re.findall(r"/Type\s*/Page[^s]", text))
for m in re.finditer(rb"stream\r?\n", data):
    start = m.end()
    end = data.find(b"endstream", start)
    if end < 0:
        continue
    try:
        inflated = zlib.decompress(data[start:end]).decode("latin-1")
    except Exception:
        continue
    counts += [int(x.group(1)) for x in re.finditer(r"/Type\s*/Pages[^>]*?/Count\s+(\d+)", inflated)]
    counts += [int(x.group(1)) for x in re.finditer(r"/Count\s+(\d+)[^>]*?/Type\s*/Pages", inflated)]
    page_objs += len(re.findall(r"/Type\s*/Page[^s]", inflated))
print(f"PAGES: page-tree counts={sorted(set(counts))}, page objects={page_objs}")
