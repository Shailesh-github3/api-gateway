from lxml import etree
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

def omml_run(text, italic=True):
    sty = "" if italic else '<m:rPr><m:sty m:val="p"/></m:rPr>'
    return f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="20"/></w:rPr><m:t>{text}</m:t></m:r>'

def build_eq1_omml():
    # T(t) = min(B, T(t_0) + r · (t - t_0))
    return parse_xml(f'''
    <m:oMathPara xmlns:m="{M_NS}" xmlns:w="{W_NS}">
      <m:oMath>
        {omml_run("T")}{omml_run("(", False)}{omml_run("t")}{omml_run(") = min(", False)}
        {omml_run("B")}{omml_run(", ", False)}{omml_run("T")}{omml_run("(", False)}
        <m:sSub><m:e>{omml_run("t")}</m:e><m:sub>{omml_run("0", False)}</m:sub></m:sSub>
        {omml_run(") + ", False)}{omml_run("r")}{omml_run(" \u00b7 (", False)}
        {omml_run("t")}{omml_run(" \u2212 ", False)}
        <m:sSub><m:e>{omml_run("t")}</m:e><m:sub>{omml_run("0", False)}</m:sub></m:sSub>
        {omml_run("))", False)}
      </m:oMath>
    </m:oMathPara>
    ''')

def build_eq2_omml():
    # J(x_1, x_2, ..., x_n) = (sum_{i=1}^n x_i)^2 / (n * sum_{i=1}^n x_i^2)
    return parse_xml(f'''
    <m:oMathPara xmlns:m="{M_NS}" xmlns:w="{W_NS}">
      <m:oMath>
        {omml_run("J")}{omml_run("(", False)}
        <m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("1", False)}</m:sub></m:sSub>
        {omml_run(", ", False)}
        <m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("2", False)}</m:sub></m:sSub>
        {omml_run(", \u2026, ", False)}
        <m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("n")}</m:sub></m:sSub>
        {omml_run(") = ", False)}
        <m:f>
          <m:num>
            <m:sSup>
              <m:e>
                {omml_run("(", False)}
                <m:nary>
                  <m:naryPr><m:chr m:val="\u2211"/></m:naryPr>
                  <m:sub>{omml_run("i")}{omml_run("=1", False)}</m:sub>
                  <m:sup>{omml_run("n")}</m:sup>
                  <m:e><m:sSub><m:e>{omml_run("x")}</m:e><m:sub>{omml_run("i")}</m:sub></m:sSub></m:e>
                </m:nary>
                {omml_run(")", False)}
              </m:e>
              <m:sup>{omml_run("2", False)}</m:sup>
            </m:sSup>
          </m:num>
          <m:den>
            {omml_run("n")}
            <m:nary>
              <m:naryPr><m:chr m:val="\u2211"/></m:naryPr>
              <m:sub>{omml_run("i")}{omml_run("=1", False)}</m:sub>
              <m:sup>{omml_run("n")}</m:sup>
              <m:e>
                <m:sSubSup>
                  <m:e>{omml_run("x")}</m:e>
                  <m:sub>{omml_run("i")}</m:sub>
                  <m:sup>{omml_run("2", False)}</m:sup>
                </m:sSubSup>
              </m:e>
            </m:nary>
          </m:den>
        </m:f>
      </m:oMath>
    </m:oMathPara>
    ''')

def insert_equation_table_after(doc, target_para, omml_elem, eq_num_str):
    tbl = doc.add_table(rows=1, cols=2)
    # Remove all borders
    tblPr = tbl._tbl.tblPr
    borders = parse_xml(f'<w:tblBorders {nsdecls("w")}><w:top w:val="none"/><w:left w:val="none"/><w:bottom w:val="none"/><w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders>')
    tblPr.append(borders)
    tbl.autofit = False
    tbl.columns[0].width = Inches(2.9)
    tbl.columns[1].width = Inches(0.5)

    c0 = tbl.cell(0, 0)
    c0.width = Inches(2.9)
    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0._p.append(omml_elem)

    c1 = tbl.cell(0, 1)
    c1.width = Inches(0.5)
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r1 = p1.add_run(eq_num_str)
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(10)

    target_para._p.addnext(tbl._tbl)

def insert_table_iii_after(doc, target_para):
    cap_p = doc.add_paragraph()
    cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap_p.paragraph_format.space_before = Pt(4)
    cap_p.paragraph_format.space_after = Pt(2)
    rc = cap_p.add_run("TABLE III. EXPERIMENTAL TESTBED ENVIRONMENT SPECIFICATIONS")
    rc.font.name = "Times New Roman"
    rc.font.size = Pt(8)
    rc.bold = True

    rows = [
        ["Component", "Verified Local Specification"],
        ["Processor (CPU)", "12th Gen Intel Core i5-1235U (10 Cores, 12 Threads)"],
        ["Memory (RAM)", "15.69 GB"],
        ["Operating System", "Windows 11 Home (Build 26300), WSL2 Ubuntu"],
        ["Container & Java", "Docker Desktop 29.7.2, Java 21.0.8 LTS"],
        ["Gateway Framework", "Spring Boot 4.1.0, Bucket4j 8.19.0, Caffeine 3.2.4"],
        ["State & Persistence", "Redis 7-alpine (Jedis), PostgreSQL 16-alpine (Flyway)"],
        ["Fault & Load Tools", "Toxiproxy 2.9.0, k6 v2.2.0"],
        ["RQ3 Workload", "35 s (5 s warmup excl.); ST 4 VUs/0.1s, PRO 1 VU/0.2s"],
    ]
    tbl = doc.add_table(rows=len(rows), cols=2)
    tbl.style = "Table Grid"
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.text = ""
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(7.5)
            if i == 0:
                r.bold = True

    sp_p = doc.add_paragraph()
    sp_p.paragraph_format.space_after = Pt(3)

    target_para._p.addnext(sp_p._p)
    target_para._p.addnext(tbl._tbl)
    target_para._p.addnext(cap_p._p)

def main():
    doc = Document("IEEE_Conference_Paper.docx")

    # 1. Polish Algorithm 1 & Reference [8] & find insertion anchors
    para_eq1 = None
    para_sec4 = None
    para_eq2 = None

    for p in doc.paragraphs:
        txt = p.text
        if "<-" in txt:
            for r in p.runs:
                r.text = r.text.replace("<-", "\u2190")
            txt = p.text
        # Algorithm 1 Unicode arrow & operator spacing
        if any(txt.startswith(pfx) for pfx in ("1:", "2:", "3:", "4:", "5:", "6:", "7:", "8:", "9:", "10:", "11:", "12:", "13:", "14:", "15:")):
            new_txt = txt.replace("<-", "\u2190")
            new_txt = new_txt.replace("meta==null", "meta == null")
            new_txt = new_txt.replace("?200:429", " ? 200 : 429")
            new_txt = new_txt.replace("Local(meta.id,tier)", "Caffeine(meta.id, tier)")
            new_txt = new_txt.replace("'bucket:'+meta.id", "'bucket:' + meta.id")
            if new_txt != txt:
                for r in p.runs:
                    r.text = ""
                if p.runs:
                    p.runs[0].text = new_txt
                else:
                    r = p.add_run(new_txt)
                    r.font.name = "Courier New"
                    r.font.size = Pt(7.5)

        # Reference [8] URL update
        if txt.startswith("[8] Oracle Corporation"):
            new_ref = "[8] Oracle Corporation, \"MessageDigest (Java SE 21 Platform),\" 2023. [Online]. Available: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html"
            for r in p.runs:
                r.text = ""
            p.runs[0].text = new_ref

        if "B. Distributed Rate Limiting, Mathematical Model" in txt:
            para_eq1 = p
        if "All server experiments were executed on a single-host Windows 11 environment (Table III)." in txt:
            para_sec4 = p
        if "D. RQ3 (Noisy-Neighbor Isolation" in txt:
            para_eq2 = p

    # 2. Fix rounding in TABLE IV (66.7 -> 66.67)
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                if "66.7" in cell.text and "66.67" not in cell.text:
                    for p in cell.paragraphs:
                        for r in p.runs:
                            r.text = r.text.replace("66.7", "66.67")

    # 3. Insert OMML equations & TABLE III
    assert para_eq1 is not None, "Could not find Section III-B paragraph"
    assert para_sec4 is not None, "Could not find Section IV first paragraph"
    assert para_eq2 is not None, "Could not find Section IV-D paragraph"

    insert_equation_table_after(doc, para_eq1, build_eq1_omml(), "(1)")
    insert_table_iii_after(doc, para_sec4)
    insert_equation_table_after(doc, para_eq2, build_eq2_omml(), "(2)")

    doc.save("IEEE_Conference_Paper_Final.docx")
    print("Saved IEEE_Conference_Paper_Final.docx")

if __name__ == "__main__":
    main()
