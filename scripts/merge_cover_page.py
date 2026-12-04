import copy
import docx
from docx.shared import Inches
from docx.oxml.ns import qn

cover_doc = docx.Document("DOC-20261121-WA0007.docx")
body_doc = docx.Document("RAAHI_Final_Project_Report.docx")

# 1. Collect all body children on Page 1 of cover_doc (before "1. Executive Summary")
cover_body = cover_doc.element.body
cover_elements = []
for child in list(cover_body):
    if child.tag.endswith("sectPr"):
        continue
    text = "".join(child.itertext()).strip()
    if text.startswith("1. Executive Summary"):
        break
    cover_elements.append(copy.deepcopy(child))

# 2. Copy all image relationships referenced in cover_elements from cover_doc to body_doc
rId_map = {}
for el in cover_elements:
    for blip in el.iter(qn("a:blip")):
        old_rid = blip.get(qn("r:embed"))
        if old_rid and old_rid not in rId_map:
            rel = cover_doc.part.rels[old_rid]
            new_rid = body_doc.part.relate_to(rel.target_part, rel.reltype)
            rId_map[old_rid] = new_rid
        if old_rid in rId_map:
            blip.set(qn("r:embed"), rId_map[old_rid])

# 3. Remove old Page 1 elements from body_doc (everything before ACKNOWLEDGMENT)
target_body = body_doc.element.body
to_remove = []
found_ack = False
for child in list(target_body):
    if child.tag.endswith("sectPr"):
        continue
    t_text = "".join(t.text or "" for t in child.iter(qn("w:t"))).strip()
    if t_text == "ACKNOWLEDGMENT":
        found_ack = True
        break
    to_remove.append(child)

assert found_ack, "Could not find ACKNOWLEDGMENT in RAAHI_Final_Project_Report.docx!"
for child in to_remove:
    target_body.remove(child)

# 4. Prepend cover_elements at index 0 of target_body (ensuring a page break at the end of Page 1 if needed)
for idx, el in enumerate(cover_elements):
    target_body.insert(idx, el)

# Ensure Page 1 ends with a page break before ACKNOWLEDGMENT
last_cover_text_has_br = any(
    br.get(qn("w:type")) == "page"
    for el in cover_elements
    for br in el.iter(qn("w:br"))
)
if not last_cover_text_has_br:
    p_br = docx.oxml.parse_xml(
        '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:r><w:br w:type="page"/></w:r></w:p>'
    )
    target_body.insert(len(cover_elements), p_br)

# Match cover page margins so Page 1 fits cleanly on 1 page without spilling to Page 2
sec = body_doc.sections[0]
sec.top_margin = Inches(0.75)
sec.bottom_margin = Inches(0.75)

out_path = "RAAHI_Submission_Report.docx"
body_doc.save(out_path)
print("Successfully merged into:", out_path)
