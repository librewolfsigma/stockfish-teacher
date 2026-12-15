"""Remove the stray hyperlink entry that add_toc_placeholders.py leaves
INSIDE the TOC field paragraph (between 'separate' and the paragraph end).
That entry carries an empty cached page number, so LibreOffice/Word render
it as a page-less duplicate of the first plain placeholder entry.
The TOC field markers (begin/instrText/separate/end) are preserved, and the
18 plain placeholder entries keep their literal page numbers.
"""
import re
import shutil
import sys
import zipfile
from pathlib import Path

path = Path(sys.argv[1])
tmp = path.with_suffix(".tmp.docx")

with zipfile.ZipFile(path) as zin:
    names = zin.namelist()
    data = {n: zin.read(n) for n in names}

doc = data["word/document.xml"].decode("utf-8")

m = re.search(r"<w:instrText[^>]*>[^<]*TOC[^<]*</w:instrText>", doc)
if not m:
    sys.exit("no TOC field found")
p_start = doc.rfind("<w:p", 0, m.start())
p_end = doc.find("</w:p>", m.start()) + len("</w:p>")
para = doc[p_start:p_end]

hyperlinks = re.findall(r"<w:hyperlink\b.*?</w:hyperlink>", para, re.S)
if not hyperlinks:
    print("no stray hyperlink inside the TOC field paragraph: nothing to do")
    sys.exit(0)

new_para = re.sub(r"<w:hyperlink\b.*?</w:hyperlink>", "", para, flags=re.S)
doc = doc[:p_start] + new_para + doc[p_end:]
print(f"removed {len(hyperlinks)} stray hyperlink entry from the TOC field paragraph")

data["word/document.xml"] = doc.encode("utf-8")
with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for n in names:
        zout.writestr(n, data[n])
shutil.move(tmp, path)
print("done:", path)
