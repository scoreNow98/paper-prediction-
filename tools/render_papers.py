"""Turn each paper in papers.json into page images and text for labelling. Usage: render_papers.py data/CS [paper ...]"""
import json
import sys
from pathlib import Path

import pymupdf

root = Path(sys.argv[1])
papers = json.loads((root / "papers.json").read_text())
for pid in sys.argv[2:] or papers:
    meta, out = papers[pid], root / "raw" / "work" / pid
    out.mkdir(parents=True, exist_ok=True)
    text = []
    with pymupdf.open(root / "raw" / "papers" / meta["file"]) as pdf:
        first, last = meta["pages"]
        for n in range(first, last + 1):
            page = pdf[n - 1]
            scale = 1100 / page.rect.height
            page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(out / f"p{n:02}.png")
            text.append(f"\n===== PDF page {n} =====\n{page.get_text()}")
    (out / "text.txt").write_text("".join(text))
    print(pid, last - first + 1, "pages")
