"""Post-process the generated docx per toc.md rules:
1. Map each section's footerReference to its footer XML part.
2. Patch footer PAGE instrText with the explicit format switch
   (Roman for the front-matter section, arabic for the body section).
3. Strip empty <w:pgNumType/> emitted for the cover section.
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
rels = data["word/_rels/document.xml.rels"].decode("utf-8")

# strip empty pgNumType (confuses WPS)
doc = doc.replace("<w:pgNumType/>", "")

# sectPr blocks in document order; classify by their pgNumType fmt
sect_blocks = re.findall(r"<w:sectPr[^>]*>.*?</w:sectPr>", doc, re.S)
rel_map = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))

plan = []  # (footer_target, fmt)
for block in sect_blocks:
    fmt = None
    if 'w:fmt="upperRoman"' in block or 'w:fmt="lowerRoman"' in block:
        fmt = "ROMAN"
    elif 'w:fmt="decimal"' in block:
        fmt = "arabic"
    for rid in re.findall(r'<w:footerReference[^>]*r:id="([^"]+)"', block):
        target = rel_map.get(rid, "")
        if target and fmt:
            plan.append((target.split("/")[-1], fmt))

patched = set()
for target, fmt in plan:
    name = f"word/{target}"
    if name not in data or target in patched:
        continue
    xml = data[name].decode("utf-8")
    xml, n = re.subn(
        r"(<w:instrText[^>]*>)\s*PAGE\s*(</w:instrText>)",
        rf"\1 PAGE \\* {fmt} \\* MERGEFORMAT \2",
        xml)
    if n:
        data[name] = xml.encode("utf-8")
        patched.add(target)
        print(f"patched {target}: {n} PAGE field(s) -> \\* {fmt}")

data["word/document.xml"] = doc.encode("utf-8")

with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for n in names:
        zout.writestr(n, data[n])
shutil.move(tmp, path)
print("post-process done:", path)
