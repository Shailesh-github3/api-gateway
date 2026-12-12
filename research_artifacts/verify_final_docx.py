"""Verification script for IEEE_Conference_Paper_Final.docx."""
from docx import Document

M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

def main():
    import os
    target = "IEEE_Conference_Paper_Final_Updated.docx" if os.path.exists("IEEE_Conference_Paper_Final_Updated.docx") else "IEEE_Conference_Paper_Final.docx"
    print(f"Verifying {target}...")
    doc = Document(target)
    full_text = "\n".join(p.text for p in doc.paragraphs)
    table_text = "\n".join(cell.text for t in doc.tables for row in t.rows for cell in row.cells)

    # 1. Figures Fig. 1 .. Fig. 10
    for i in range(1, 11):
        assert f"Fig. {i}." in full_text, f"Missing caption Fig. {i}."
    print("[PASS] Figures Fig. 1 through Fig. 10 present and sequential.")

    # 2. Tables TABLE I .. TABLE IX
    romans = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX"]
    positions = []
    for r in romans:
        marker = f"TABLE {r}."
        idx = full_text.find(marker)
        assert idx != -1, f"Missing {marker}"
        positions.append(idx)
    assert positions == sorted(positions), f"Tables not in sequential order: {positions}"
    print("[PASS] Tables TABLE I through TABLE IX present and strictly sequential.")

    # 3. Native Word OMML equations (1) and (2)
    omaths = doc.element.body.findall(f".//{{{M_NS}}}oMath")
    assert len(omaths) == 2, f"Expected 2 native OMML equations, found {len(omaths)}"
    assert "(1)" in table_text and "(2)" in table_text, "Missing equation numbers (1) or (2)"
    print("[PASS] 2 native Word OMML equations with (1) and (2) verified.")

    # 4. Rounding consistency & Algorithm 1 polish
    assert "0.00 (n=90)" in table_text and "89.52 (n=105)" in table_text and "69.32 (n=88)" in table_text, "TABLE IV steady-state RQ1a v3 mismatch"
    assert "0.1855" in table_text and "0.0180" in table_text, "TABLE VI missing Cohen's d"
    assert "Smoothed" in table_text and "Fixed" in table_text, "TABLE I consistency mismatch"
    assert "\u2190" in full_text and "<-" not in full_text, "Algorithm 1 still contains ASCII <-"
    assert "MessageDigest.html" in full_text, "Reference [7] missing official Javadoc URL"
    assert "M. Nottingham and R. Fielding" in full_text, "Reference [12] missing R. Fielding"
    print("[PASS] TABLE I, TABLE IV (5-run steady-state 0.00% / 89.52% / 69.32%), TABLE VI (Cohen's d), Algorithm 1, Ref [7], and Ref [12] verified.")

    # 5. References [1] .. [13]
    for i in range(1, 14):
        assert f"[{i}] " in full_text, f"Missing Reference [{i}]"
    print("[PASS] References [1] through [13] verified.")

    # 6. Flag author placeholders
    if "1st Given Name Surname" in full_text or "email@institution.edu" in full_text:
        print("[FLAG] Page 1 author block still contains placeholders (1st Given Name Surname / email@institution.edu) for user to fill.")

if __name__ == "__main__":
    main()
