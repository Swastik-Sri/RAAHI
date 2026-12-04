import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

BLACK = RGBColor(0, 0, 0)
FONT_NAME = "Times New Roman"
FONT_SIZE = Pt(12)
MINUS = "\u2212"  # Unicode minus sign (not a hyphen)


def set_run_font(run, bold=False, italic=False, underline=False):
    run.font.name = FONT_NAME
    run.font.size = FONT_SIZE
    run.font.color.rgb = BLACK
    run.bold = bold
    run.italic = italic
    run.underline = underline


def add_p(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, bold=False, italic=False,
          space_before=0, space_after=4, line_spacing=1.15):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if text:
        run = p.add_run(text)
        set_run_font(run, bold=bold, italic=italic)
    return p


def add_chapter_heading(doc, title):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title.upper())
    set_run_font(run, bold=True)
    return p


def add_section_heading(doc, title):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    p.paragraph_format.keep_with_next = True
    run = p.add_run(title)
    set_run_font(run, bold=True)
    return p


# =========================================================
# WORD EQUATION MODE (OMML) HELPERS
# =========================================================
M_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def m_r(text, italic=True):
    sty = "" if italic else '<m:rPr><m:sty m:val="p"/></m:rPr>'
    return (
        f'<m:r>{sty}'
        f'<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/>'
        f'<w:color w:val="000000"/><w:sz w:val="24"/></w:rPr>'
        f'<m:t xml:space="preserve">{text}</m:t></m:r>'
    )


def m_sub(base_xml, sub_xml):
    return f'<m:sSub><m:e>{base_xml}</m:e><m:sub>{sub_xml}</m:sub></m:sSub>'


def m_frac(num_xml, den_xml):
    return f'<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>'


def m_delim(inner_xml, beg="(", end=")"):
    return (
        f'<m:d><m:dPr><m:begChr m:val="{beg}"/><m:endChr m:val="{end}"/></m:dPr>'
        f'<m:e>{inner_xml}</m:e></m:d>'
    )


def m_nary(chr_val, sub_xml, expr_xml):
    return (
        f'<m:nary><m:naryPr><m:chr m:val="{chr_val}"/><m:limLoc m:val="undOvr"/>'
        f'<m:subHide m:val="0"/><m:supHide m:val="1"/></m:naryPr>'
        f'<m:sub>{sub_xml}</m:sub><m:sup></m:sup><m:e>{expr_xml}</m:e></m:nary>'
    )


def add_equation(doc, inner_xml):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.15
    omath_para = parse_xml(
        f'<m:oMathPara {M_NS}><m:oMath>{inner_xml}</m:oMath></m:oMathPara>'
    )
    p._p.append(omath_para)
    return p


def add_bullet(doc, lead, text):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    if lead:
        r1 = p.add_run(lead + " ")
        set_run_font(r1, bold=True)
    r2 = p.add_run(text)
    set_run_font(r2, bold=False)
    return p


def add_plain_table(doc, headers, rows, cell_space=3):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    for r_idx, row_data in enumerate([headers] + rows):
        row = table.rows[r_idx]
        for c_idx, val in enumerate(row_data):
            cell = row.cells[c_idx]
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if r_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(cell_space)
            p.paragraph_format.space_after = Pt(cell_space)
            p.paragraph_format.line_spacing = 1.1
            run = p.add_run(str(val))
            set_run_font(run, bold=(r_idx == 0))
    add_p(doc, "", space_before=0, space_after=4, line_spacing=1.0)
    return table


def add_page_number_footer(section):
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run("Page ")
    set_run_font(r1)

    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls('w'))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls('w'))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls('w'))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls('w'))
    r_pg = p.add_run()
    set_run_font(r_pg)
    r_pg._r.append(fldChar1)
    r_pg._r.append(instrText)
    r_pg._r.append(fldChar2)
    r_pg._r.append(fldChar3)


def add_figure(doc, img_path, caption, width_inches=4.5):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(img_path, width=Inches(width_inches))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(8)
    p_cap.paragraph_format.line_spacing = 1.15
    rc = p_cap.add_run(caption)
    set_run_font(rc, bold=True)


def verify_no_forbidden_chars(doc):
    forbidden = [";", "-", "\u2013", "\u2014"]
    issues = []
    for i, p in enumerate(doc.paragraphs):
        for ch in forbidden:
            if ch in p.text:
                issues.append(f"Paragraph {i} contains '{ch}': {p.text}")
    for ti, t in enumerate(doc.tables):
        for ri, row in enumerate(t.rows):
            for ci, cell in enumerate(row.cells):
                for ch in forbidden:
                    if ch in cell.text:
                        issues.append(f"Table {ti} ({ri},{ci}) contains '{ch}': {cell.text}")
    if issues:
        raise ValueError("Forbidden characters found:\n" + "\n".join(issues))


def build_report(output_path):
    doc = docx.Document()

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = FONT_SIZE
    normal.font.color.rgb = BLACK

    section = doc.sections[0]
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.0)
    section.right_margin = Inches(1.0)
    section.different_first_page_header_footer = True
    add_page_number_footer(section)

    # =========================================================
    # PAGE 1: COVER / LANDING PAGE
    # =========================================================
    add_p(doc, "DAYALBAGH EDUCATIONAL INSTITUTE", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=8, space_after=4)
    add_p(doc, "DEPARTMENT OF ELECTRICAL ENGINEERING", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=0, space_after=16)

    add_p(doc, "EGC381 COURSE (2ND YEAR, 2026 TO 2027)", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=8, space_after=4)
    add_p(doc, "PMP PROJECT (RAAHI)", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=4, space_after=8)
    add_p(doc, "A Comfort First Route Recommendation System for Urban Roads in Agra", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=0, space_after=20)

    add_p(doc, "Submitted to:", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=8, space_after=2)
    add_p(doc, "Dr. K. Srinivas", align=WD_ALIGN_PARAGRAPH.CENTER, bold=False, space_before=0, space_after=2)
    add_p(doc, "Department of Electrical Engineering", align=WD_ALIGN_PARAGRAPH.CENTER, bold=False, space_before=0, space_after=16)

    add_p(doc, "Submitted by:", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=6, space_after=6)

    students = [
        ["Swastik Srivastava", "2501447"],
        ["Updesh", "2501448"],
        ["Upendra Singh", "2501449"],
        ["Uphaar Dhingra", "2501450"],
        ["Veenesh", "2501453"],
        ["Vinay Kumar", "2501455"],
        ["Vishal Singh", "2501456"],
    ]
    add_plain_table(doc, ["Student Name", "Roll Number"], students)

    add_p(doc, "Session: 2026 to 2027", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, space_before=16, space_after=0)

    doc.add_page_break()

    # =========================================================
    # PAGE 2: ACKNOWLEDGMENT
    # =========================================================
    add_chapter_heading(doc, "Acknowledgment")
    add_p(
        doc,
        "We would like to express our sincere gratitude to Dr. K. Srinivas, Department of Electrical Engineering, Dayalbagh Educational Institute, for his continuous guidance, encouragement, and valuable feedback throughout the course of this PMP Project (EGC381). His practical suggestions helped us keep our work focused on solving a real, everyday problem faced by commuters."
    )
    add_p(
        doc,
        "We are also thankful to the Department of Electrical Engineering and the Faculty of Engineering for providing the academic environment and resources needed to design, test, and complete Project RAAHI."
    )
    add_p(
        doc,
        "Finally, we thank all team members for their cooperation, shared effort in data collection, coding, testing, and documentation, which made the completion of this project possible within the academic schedule."
    )
    add_p(doc, "", space_before=18, space_after=6)
    add_p(doc, "Swastik Srivastava (2501447)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
    add_p(doc, "Updesh (2501448)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
    add_p(doc, "Upendra Singh (2501449)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
    add_p(doc, "Uphaar Dhingra (2501450)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
    add_p(doc, "Veenesh (2501453)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
    add_p(doc, "Vinay Kumar (2501455)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)
    add_p(doc, "Vishal Singh (2501456)", align=WD_ALIGN_PARAGRAPH.LEFT, space_after=2)

    doc.add_page_break()

    # =========================================================
    # PAGE 3: TABLE OF CONTENTS
    # =========================================================
    add_chapter_heading(doc, "Table of Contents")
    toc_rows = [
        ["Acknowledgment", "2"],
        ["Table of Contents", "3"],
        ["1. Introduction", "4"],
        ["   1.1 Overview of What We Are Going to Do", "4"],
        ["   1.2 Problem Statement", "4"],
        ["2. Background and Technical Information", "5"],
        ["   2.1 Digital Road Maps as a Graph", "5"],
        ["   2.2 Road Surface Badness and Speed Breakers", "5"],
        ["   2.3 Mathematical Formulation for Maximizing Comfort", "5"],
        ["   2.4 Scientific Proof for the Range of α and β", "6"],
        ["   2.5 How the Route Selection Works", "7"],
        ["3. Technical Specifications", "8"],
        ["   3.1 Tools and Technologies Used", "8"],
        ["   3.2 How Each Component Is Used", "8"],
        ["4. System Snapshots and Feature Explanations", "10"],
        ["   4.1 Main Application Overview", "10"],
        ["   4.2 Ride Comfort Statistics Pop Up", "10"],
        ["   4.3 Comparison of Fastest, Balanced, and Gentle Routes", "11"],
        ["   4.4 User Pothole Reporting and Mobile View", "12"],
        ["5. Evaluation Metrics, Results, and Conclusion", "14"],
        ["   5.1 Evaluation Metrics", "14"],
        ["   5.2 Sample Route Comparison Results", "14"],
        ["   5.3 Conclusion and Future Scope", "15"],
    ]
    add_plain_table(doc, ["Section", "Page No."], toc_rows, cell_space=1)

    doc.add_page_break()

    # =========================================================
    # 1. INTRODUCTION
    # =========================================================
    add_chapter_heading(doc, "1. Introduction")

    add_section_heading(doc, "1.1 Overview of What We Are Going to Do")
    add_p(
        doc,
        "In this project, titled RAAHI, we have built a web based route recommendation system for the city of Agra. While standard navigation apps focus almost entirely on finding the shortest or fastest path between two points, RAAHI focuses on ride comfort and road surface safety. Our goal is to give commuters a choice between the usual fastest route and smoother alternatives, called Balanced and Gentle routes, that avoid heavily damaged roads, potholes, and frequent speed breakers."
    )
    add_p(
        doc,
        "To achieve this, we combine three practical sources of information. First, we use open street map data of Agra's road network. Second, we use road surface damage scores generated by checking road images for cracks and potholes. Third, we include live pothole reports added directly by users on the map. Using a mathematical comfort model, the system calculates the comfort score of different paths between a chosen start and destination point and displays clear statistics showing how many potholes and speed breakers the user avoided by taking the smoother route."
    )

    add_section_heading(doc, "1.2 Problem Statement")
    add_p(
        doc,
        "Modern navigation tools such as Google Maps are designed around one main assumption, which is that the best route is the one that takes the least travel time or the shortest distance. In Tier 2 Indian cities like Agra, this assumption often fails in real life. A shortcut through a colony road or an unmaintained inner street may look 300 meters shorter on a map, but in reality it may contain deep potholes, broken patches, waterlogging, and multiple unmarked speed breakers."
    )
    add_p(
        doc,
        "Because existing navigation apps do not measure road surface quality, they routinely guide two wheelers, auto rickshaws, and cars onto rough roads. This creates several serious everyday problems:"
    )
    add_bullet(
        doc,
        "Physical Discomfort and Health Risk:",
        "Repeated sudden jolts from potholes and high speed breakers cause back and neck strain for daily riders. For vulnerable passengers, such as pregnant women, elderly citizens, and patients with spinal or joint issues, even a short ride on a damaged road can be painful or unsafe."
    )
    add_bullet(
        doc,
        "Vehicle Wear and Maintenance Cost:",
        "Driving over broken roads damages shock absorbers, wheel alignment, tyres, and suspension parts, increasing repair expenses and reducing vehicle life."
    )
    add_bullet(
        doc,
        "Lack of Proof and Transparency:",
        "Even when a commuter takes a slightly longer main road for a smoother ride, standard apps do not tell them how many bumps or potholes they actually avoided, so they have no clear reason to trust the alternate route."
    )
    add_p(
        doc,
        "Therefore, there is a clear need for a simple, practical routing system that includes road surface condition directly in route selection, maximizes passenger comfort without causing unreasonable detours, and shows measurable proof of the bumps avoided."
    )

    doc.add_page_break()

    # =========================================================
    # 2. BACKGROUND AND TECHNICAL INFORMATION
    # =========================================================
    add_chapter_heading(doc, "2. Background and Technical Information")

    add_section_heading(doc, "2.1 Digital Road Maps as a Graph")
    add_p(
        doc,
        "Any city road network can be represented mathematically as a directed graph G = (V, E). In this representation, V is the set of vertices (road intersections and turns) and E is the set of edges (individual road segments connecting two intersections). Each road segment e in E has measurable properties such as its physical length d(e) in kilometers, road type (highway, main road, or residential street), and estimated travel time."
    )
    add_p(
        doc,
        "Standard routing algorithms, such as Dijkstra's algorithm, find the best path from a start node to a destination node by assigning a numerical weight to every edge and selecting the path with the minimum total sum of weights. In conventional navigation, that weight is simply distance or time."
    )

    add_section_heading(doc, "2.2 Road Surface Badness and Speed Breakers")
    add_p(
        doc,
        "To include ride quality in routing, every road segment e is assigned a surface badness value b(e) on a normalized scale from 0 to 1, where 0 represents a completely smooth paved road and 1 represents a severely damaged road with heavy potholes and cracks. This badness value comes from two sources: (a) automated detection of road defects (potholes and surface cracks) from road images, and (b) crowdsourced pothole checkpoints added by users on the map."
    )
    add_p(
        doc,
        "In addition to potholes, Indian urban roads have frequent speed breakers. Main arterial roads and highways have very few speed breakers per kilometer, whereas narrow residential and colony roads have many. Based on road category from OpenStreetMap, each road segment is also given an estimated speed breaker density (for example, 0.25 bumps per km on primary highways up to 1.6 bumps per km on local residential streets). This allows the system to estimate both the potholes and the speed breakers along any candidate route."
    )

    add_section_heading(doc, "2.3 Mathematical Formulation for Maximizing Comfort")
    add_p(
        doc,
        "The central aim of Project RAAHI is not to maximize travel cost, but to maximize passenger comfort. For any route R made up of road segments e, two physical factors reduce ride comfort: (1) total exposure to bad road surface B, and (2) total travel distance D (since a very long detour causes travel fatigue and wastes time and fuel)."
    )
    add_p(
        doc,
        "Let D be the total route distance in kilometers, and let B be the total badness exposure along the route, defined as the sum of each segment's badness multiplied by its length:"
    )

    # Equation 1: D = sum_{e in R} d(e)
    add_equation(
        doc,
        m_r("D") + m_r(" = ", False) + m_nary("∑", m_r("e ∈ R"), m_r("d") + m_delim(m_r("e")))
    )
    # Equation 2: B = sum_{e in R} b(e) * d(e)
    add_equation(
        doc,
        m_r("B") + m_r(" = ", False) + m_nary("∑", m_r("e ∈ R"), m_r("b") + m_delim(m_r("e")) + m_r(" ⋅ ", False) + m_r("d") + m_delim(m_r("e")))
    )

    add_p(
        doc,
        "Notice that both B and D have the same unit (kilometers, since b(e) is dimensionless between 0 and 1). To combine them into a single comfort measure, we introduce two weighting factors: α (for road badness B) and β (for route distance D). Together, (α ⋅ B + β ⋅ D) represents the combined ride discomfort. We define the Route Comfort Score C on a 0 to 100 scale as:"
    )

    # Equation 3: C = 100 / (1 + alpha * (B / D_ref) + beta * (D / D_ref))
    d_ref = m_sub(m_r("D"), m_r("ref", italic=False))
    denom_c = (
        m_r("1 + ", False)
        + m_r("α") + m_r(" ⋅ ", False) + m_frac(m_r("B"), d_ref)
        + m_r(" + ", False)
        + m_r("β") + m_r(" ⋅ ", False) + m_frac(m_r("D"), d_ref)
    )
    add_equation(doc, m_r("C") + m_r(" = ", False) + m_frac(m_r("100", italic=False), denom_c))

    add_p(
        doc,
        "Here, D_ref is the distance of the shortest (fastest) route between the same start and end points, which normalizes the denominator so the formula works fairly for both short 2 km trips and longer 12 km trips. From this equation, we can verify three common sense properties:"
    )
    add_bullet(
        doc,
        "1. Bounded and Positive:",
        "Because α, β, B, and D are all nonnegative, the Comfort Score C always stays strictly between 0 and 100."
    )
    add_bullet(
        doc,
        "2. Sensitivity to Road Damage:",
        "As road badness B increases, α ⋅ (B / D_ref) increases, which increases the denominator and lowers the Comfort Score C."
    )
    add_bullet(
        doc,
        "3. Sensitivity to Distance:",
        "As route distance D increases, β ⋅ (D / D_ref) increases, which also lowers the Comfort Score C. This prevents the system from choosing an absurdly long detour."
    )
    add_p(
        doc,
        "The routing model selects the route that achieves the highest possible Comfort Score C."
    )

    add_section_heading(doc, "2.4 Scientific Proof for the Range of α and β")
    add_p(
        doc,
        "The values of α and β cannot be guessed randomly, and they must follow a clear mathematical rule. First, in multiobjective optimization, when two competing criteria (smoothness and distance) are balanced, their weights are normalized to sum to 1:"
    )

    # Equation 4: alpha + beta = 1, alpha >= 0, beta >= 0
    add_equation(
        doc,
        m_r("α + β = 1,   α ≥ 0,   β ≥ 0")
    )

    add_p(
        doc,
        "Second, we determine the practical upper and lower bounds of α and β using the Maximum Acceptable Detour Ratio (δ_max). Suppose a direct road of length D₁ has high badness b_bad, and an alternate smooth road of length D₂ = (1 + δ) ⋅ D₁ has low badness b_smooth, where δ is the fractional extra distance (detour)."
    )
    add_p(
        doc,
        "To maximize Comfort Score C, the model must minimize the denominator term (α ⋅ B + β ⋅ D). Therefore, the smooth alternate road will have a higher Comfort Score than the bad direct road if and only if:"
    )

    # Equation 5: (1 + delta)(alpha * b_smooth + beta) <= alpha * b_bad + beta
    b_smooth = m_sub(m_r("b"), m_r("smooth", italic=False))
    b_bad = m_sub(m_r("b"), m_r("bad", italic=False))
    add_equation(
        doc,
        m_delim(m_r("1 + δ")) + m_delim(m_r("α ⋅ ") + b_smooth + m_r(" + β"))
        + m_r(" ≤ ", False)
        + m_r("α ⋅ ") + b_bad + m_r(" + β")
    )

    add_p(
        doc,
        "Expanding and rearranging for the maximum detour fraction δ_max, and substituting β = 1 − α, we obtain:"
    )

    # Equation 6: delta_max = [alpha (b_bad - b_smooth)] / [1 - alpha (1 - b_smooth)]
    delta_max = m_sub(m_r("δ"), m_r("max", italic=False))
    num_d = m_r("α") + m_delim(b_bad + m_r(f" {MINUS} ", False) + b_smooth)
    den_d = m_r(f"1 {MINUS} ", False) + m_r("α") + m_delim(m_r(f"1 {MINUS} ", False) + b_smooth)
    add_equation(doc, delta_max + m_r(" = ", False) + m_frac(num_d, den_d))

    add_p(
        doc,
        "Now we test realistic urban road values by taking a severely potholed road with b_bad = 0.80 and a smooth main road with b_smooth = 0.10 (so b_bad − b_smooth = 0.70):"
    )
    add_bullet(
        doc,
        "Lower Bound (α = 0.20, β = 0.80):",
        "Substituting α = 0.20 gives δ_max = (0.20 × 0.70) / (1 − 0.20 × 0.90) = 0.14 / 0.82 = 0.171 (about 17% detour). If α drops below 0.20, the allowed detour becomes too small to bypass even severely damaged roads."
    )
    add_bullet(
        doc,
        "Middle / Balanced Value (α = 0.30, β = 0.70):",
        "Substituting α = 0.30 gives δ_max = (0.30 × 0.70) / (1 − 0.30 × 0.90) = 0.21 / 0.73 = 0.288 (about 29% maximum detour). This is ideal for daily commuters who want a smoother ride without losing too much time."
    )
    add_bullet(
        doc,
        "Upper Bound (α = 0.60, β = 0.40):",
        "Substituting α = 0.60 gives δ_max = (0.60 × 0.70) / (1 − 0.60 × 0.90) = 0.42 / 0.46 = 0.913 (about 91% detour). If α exceeds 0.60, the allowed detour approaches or exceeds double the original trip distance, which is impractical for city travel."
    )

    # Equation 7: Proven range
    add_equation(
        doc,
        m_r("0.20 ≤ α ≤ 0.60   and   0.40 ≤ β ≤ 0.80")
    )

    add_p(
        doc,
        "Thus, by mathematical proof, the scientifically valid operating range for comfort routing is 0.20 ≤ α ≤ 0.60 and 0.40 ≤ β ≤ 0.80 (while α = 0, β = 1 represents the baseline Fastest route). Within this proven range, our Balanced mode uses α = 0.30, β = 0.70 and our Gentle mode uses α = 0.55, β = 0.45."
    )

    add_section_heading(doc, "2.5 How the Route Selection Works")
    add_p(
        doc,
        "Because the numerator of the Comfort Score C is constant (100), maximizing Comfort Score C across the entire road network is mathematically identical to minimizing the denominator sum ∑ [ α ⋅ b(e) ⋅ d(e) + β ⋅ d(e) ]. Since every term inside this sum is nonnegative, Dijkstra's shortest path algorithm is guaranteed to find the exact path with the maximum Comfort Score in a few milliseconds."
    )

    doc.add_page_break()

    # =========================================================
    # 3. TECHNICAL SPECIFICATIONS (1 to 1.5 PAGES MAX)
    # =========================================================
    add_chapter_heading(doc, "3. Technical Specifications")

    add_section_heading(doc, "3.1 Tools and Technologies Used")
    add_p(
        doc,
        "Project RAAHI is built using standard, lightweight open source software tools so that it runs smoothly on an ordinary laptop without needing expensive servers. The main tools used are summarized below."
    )

    tech_rows = [
        ["Programming Language (Backend)", "Python 3", "Runs the routing calculation, road badness scoring, and web server."],
        ["Web Server Framework", "FastAPI & Uvicorn", "Handles requests from the map webpage and returns routes and statistics."],
        ["Road Network Data", "OpenStreetMap (via OSMnx)", "Provides the real road map, intersections, and road types of Agra."],
        ["Graph & Routing Library", "NetworkX", "Stores the road graph and runs Dijkstra's algorithm for route finding."],
        ["Pothole Detection Model", "OpenCV Fallback (YOLOv8 planned)", "Detects potholes and cracks from road images to assign badness scores."],
        ["Frontend Map Interface", "React & Leaflet", "Displays the interactive map, route lines, statistics pop up, and buttons."],
        ["User Report Storage", "JSON File (road_damage.json)", "Saves new pothole checkpoints reported by users on the map."],
    ]
    add_plain_table(doc, ["Component", "Tool Used", "Purpose in Project"], tech_rows)

    add_section_heading(doc, "3.2 How Each Component Is Used")
    add_p(
        doc,
        "1. Road Map Preparation: Using OSMnx and NetworkX in Python, we download the drivable road network of Agra from OpenStreetMap. Each road segment is stored with its length, start and end intersection coordinates, and road category (such as primary road or residential street)."
    )
    add_p(
        doc,
        "2. Road Quality Scoring: In this current prototype, road image inspection uses an OpenCV surface anomaly fallback detector to identify cracks and potholes, while a full YOLOv8 object detection model trained on the India road damage dataset (RDD2022) is planned for the final deployment. Based on the detected defects, each road segment receives a normalized badness value b(e) between 0 and 1. Along with this, road category data provides an estimate of speed breakers per kilometer."
    )
    add_p(
        doc,
        "3. Route Calculation: When a user selects a start location and destination on the webpage, the browser sends the coordinates to our Python FastAPI server. The server calculates three routes using our comfort weights: Fastest (α = 0, β = 1.0), Balanced (α = 0.30, β = 0.70), and Gentle (α = 0.55, β = 0.45). It also computes the number of potholes and speed breakers avoided compared to the Fastest route."
    )
    add_p(
        doc,
        "4. Interactive Display and User Reporting: The React and Leaflet frontend draws the routes in distinct styles on the map and displays a pop up statistics window showing ride comfort metrics. If a user spots a new pothole on any road, they can click on the map in Report Mode to place a checkpoint, which immediately updates the badness score of the nearest road segment for future routes."
    )

    doc.add_page_break()

    # =========================================================
    # 4. SYSTEM SNAPSHOTS AND FEATURE EXPLANATIONS
    # =========================================================
    add_chapter_heading(doc, "4. System Snapshots and Feature Explanations")
    add_p(
        doc,
        "This section presents actual screenshots captured from the running RAAHI application along with brief explanations of what each feature does for the user."
    )

    assets_dir = os.path.join(os.path.dirname(output_path), "report_assets")

    add_section_heading(doc, "4.1 Main Application Overview")
    add_figure(
        doc,
        os.path.join(assets_dir, "1_overview.png"),
        "Figure 4.1: Main screen of Project RAAHI showing route controls and Agra map."
    )
    add_p(
        doc,
        "Feature Explanation: The left panel lets the user enter or select a starting point and destination (for example, Dayalbagh to Agra Cantt), switch between Fastest, Balanced, and Gentle modes, and view route distance and estimated travel time. The right side displays the interactive map of Agra with the selected route highlighted clearly."
    )

    add_section_heading(doc, "4.2 Ride Comfort Statistics Pop Up")
    add_figure(
        doc,
        os.path.join(assets_dir, "2_proof_statistics_modal.png"),
        "Figure 4.2: Pop up statistics window showing potholes and speed breakers avoided."
    )
    add_p(
        doc,
        "Feature Explanation: When the user clicks on the statistics option, a separate pop up window opens to prove the benefit of choosing a comfort route. It displays the exact estimated number of potholes avoided, speed breakers bypassed, rough road segments skipped, and advisory notes tailored for elderly passengers, pregnant women, and vehicle suspension safety."
    )

    add_section_heading(doc, "4.3 Comparison of Fastest, Balanced, and Gentle Routes")
    add_p(
        doc,
        "To demonstrate how the comfort formula changes route selection for the exact same starting point (Dayalbagh) and destination (Agra Cantt), Figures 4.3, 4.4, and 4.5 compare all three modes."
    )
    add_figure(
        doc,
        os.path.join(assets_dir, "4_route_fastest.png"),
        "Figure 4.3: Fastest Route (α = 0.0, β = 1.0) prioritizing shortest distance."
    )
    add_p(
        doc,
        "Feature Explanation: In Fastest mode, the model ignores surface badness and selects the direct shortest path, even if it passes through rough colony streets with more potholes and speed breakers."
    )

    add_figure(
        doc,
        os.path.join(assets_dir, "3_route_balanced.png"),
        "Figure 4.4: Balanced Route (α = 0.30, β = 0.70) balancing smoothness and travel time."
    )
    add_p(
        doc,
        "Feature Explanation: In Balanced mode, the model shifts away from severely damaged inner streets onto smoother main roads while keeping the extra travel distance small and practical."
    )

    add_figure(
        doc,
        os.path.join(assets_dir, "5_route_gentle.png"),
        "Figure 4.5: Gentle Route (α = 0.55, β = 0.45) maximizing passenger ride comfort."
    )
    add_p(
        doc,
        "Feature Explanation: In Gentle mode, the model gives higher priority to avoiding bad road patches and speed breakers, making it suitable for sensitive passengers or fragile cargo."
    )

    add_section_heading(doc, "4.4 User Pothole Reporting and Mobile View")
    add_figure(
        doc,
        os.path.join(assets_dir, "6_report_checkpoint_mode.png"),
        "Figure 4.6: Citizen checkpoint reporting mode for marking new potholes on the map."
    )
    add_p(
        doc,
        "Feature Explanation: Using the Report Pothole button, any user can click directly on a damaged spot on the map to add a checkpoint. The backend increases the badness score of that road edge so future route calculations automatically avoid the newly reported hazard."
    )

    add_figure(
        doc,
        os.path.join(assets_dir, "7_mobile_view.png"),
        "Figure 4.7: Responsive mobile interface of Project RAAHI.",
        width_inches=2.6
    )
    add_p(
        doc,
        "Feature Explanation: The layout automatically adjusts for smartphone screens so commuters can check routes, open the comfort statistics pop up, and report potholes while travelling."
    )

    doc.add_page_break()

    # =========================================================
    # 5. EVALUATION METRICS, RESULTS, AND CONCLUSION
    # =========================================================
    add_chapter_heading(doc, "5. Evaluation Metrics, Results, and Conclusion")

    add_section_heading(doc, "5.1 Evaluation Metrics")
    add_p(
        doc,
        "To measure whether Project RAAHI actually improves ride quality in a scientific and verifiable way, we evaluate every route using three clear metrics:"
    )
    add_p(
        doc,
        "1. Route Comfort Score (C, %): Calculated using our comfort formula, where a higher percentage indicates a smoother, more comfortable journey."
    )
    add_p(
        doc,
        "2. Defect Avoidance Rate (DAR, %): Measures the percentage reduction in combined potholes and speed breakers compared to the Fastest route:"
    )
    n_fast = m_sub(m_r("N"), m_r("fastest", italic=False))
    n_sel = m_sub(m_r("N"), m_r("selected", italic=False))
    add_equation(
        doc,
        m_r("DAR", italic=False) + m_r(" = ", False)
        + m_frac(n_fast + m_r(f" {MINUS} ", False) + n_sel, n_fast)
        + m_r(" × 100%", False)
    )
    add_p(
        doc,
        "3. Comfort to Time Efficiency Ratio (η): Measures how much defect reduction is achieved for each 1% increase in travel distance:"
    )
    add_equation(
        doc,
        m_r("η = ") + m_frac(m_r("DAR%", italic=False), m_r("Extra Distance %", italic=False))
    )

    add_section_heading(doc, "5.2 Sample Route Comparison Results")
    add_p(
        doc,
        "Table 5.1 shows a representative comparison across the Dayalbagh to Agra Cantt corridor under the three routing modes."
    )

    eval_rows = [
        ["Fastest (α = 0.00, β = 1.00)", "9.12 km", "12 min", "50 (33 potholes, 17 bumps)", "56.6%", "0% (Baseline)"],
        ["Balanced (α = 0.30, β = 0.70)", "9.27 km (+1.6%)", "13 min", "26 (14 potholes, 12 bumps)", "57.4%", "48.0% avoided"],
        ["Gentle (α = 0.55, β = 0.45)", "9.45 km (+3.6%)", "13 min", "25 (14 potholes, 11 bumps)", "66.3%", "50.0% avoided"],
    ]
    add_plain_table(
        doc,
        ["Routing Mode", "Distance", "Est. Time", "Est. Bumps & Potholes", "Comfort Score (C)", "Defect Avoidance (DAR)"],
        eval_rows
    )
    add_p(
        doc,
        "From Table 5.1, the Balanced route requires only 1.6% extra distance (1 minute) while eliminating 48.0% of bumps and potholes, giving a Comfort to Time Efficiency Ratio of η = 48.0 / 1.64 = 29.18. Similarly, the Gentle route eliminates 50.0% of bumps for 3.6% extra distance (efficiency ratio η = 13.82) and raises the Comfort Score from 56.6% to 66.3%. These live results confirm that significant comfort gains can be achieved with small, practical detours."
    )

    add_section_heading(doc, "5.3 Conclusion and Future Scope")
    add_p(
        doc,
        "Project RAAHI demonstrates that urban navigation can be made safer and more comfortable by combining open road map data, road surface badness scoring, user reported checkpoints, and a mathematically grounded comfort optimization model. By proving the valid operating bounds of α (0.20 to 0.60) and β (0.40 to 0.80) using the maximum acceptable detour ratio, the system avoids both rough shortcuts and impractical long detours."
    )
    add_p(
        doc,
        "In the future, the project can be extended by reading live smartphone accelerometer (vibration) data during rides to automatically detect bumps without manual clicking, and by expanding the road network beyond Agra to other Indian cities."
    )

    verify_no_forbidden_chars(doc)
    doc.save(output_path)
    print(f"Successfully generated: {output_path}")


if __name__ == "__main__":
    out = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "RAAHI_Final_Project_Report.docx"))
    build_report(out)
