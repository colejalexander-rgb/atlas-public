"""A resume version as a Word file, a PDF and plain text (JOB-31). One column, no tables and no pictures, so that an employer's
system can read it. It writes nothing that it was not given."""
import io
from datetime import datetime, timezone
from xml.sax.saxutils import escape
from docx import Document
from docx.shared import Inches, Pt
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate

SECTIONS = dict(work="Experience",projects="Projects",education="Education",certifications="Certifications",skills="Skills")

def heading(e):
    """The first line of an entry and the line under it."""
    return ", ".join(x for x in (e["title"],e["org"]) if x)," | ".join(x for x in (e["place"],e["dates"]) if x)

def flow(doc):
    """The whole resume as (kind of line, text), in the order it is read. doc: name, contact and entries."""
    out = [("name",doc["name"])] if doc["name"] else []
    if doc["contact"]: out.append(("contact"," | ".join(doc["contact"])))
    for kind,title in SECTIONS.items():
        entries = [e for e in doc["entries"] if e["kind"]==kind]
        if not entries: continue
        out.append(("section",title))
        for e in entries:
            first,under = heading(e)
            if kind=="skills":      # one line for each group, which reads better than a list of single words
                out.append(("line",": ".join(x for x in (first,"; ".join(e["lines"])) if x)))
                continue
            if first and first.casefold()!=title.casefold(): out.append(("head",first))      # not the section's name twice
            if under: out.append(("under",under))
            out += [("bullet",x) for x in e["lines"]]
    return out

def text(doc):
    return "\n".join(("\n" if k=="section" else "")+("- " if k=="bullet" else "")+(t.upper() if k=="section" else t) for k,t in flow(doc)).strip()

def unwritable(doc):
    """The first character that the PDF's built-in letters do not have, or nothing."""
    for _,t in flow(doc):
        for ch in t:
            try: ch.encode("cp1252")
            except UnicodeEncodeError: return ch

def pdf(doc):
    """(the file, how many pages)."""
    base = ParagraphStyle("line",fontName="Helvetica",fontSize=9.5,leading=11.5)
    styles = dict(line=base,name=ParagraphStyle("name",base,fontName="Helvetica-Bold",fontSize=15,leading=18),contact=base,
        section=ParagraphStyle("section",base,fontName="Helvetica-Bold",fontSize=10.5,leading=13,spaceBefore=6,spaceAfter=1),
        head=ParagraphStyle("head",base,fontName="Helvetica-Bold",spaceBefore=3),under=base,
        bullet=ParagraphStyle("bullet",base,leftIndent=12,bulletIndent=2))
    out = io.BytesIO()
    made = SimpleDocTemplate(out,pagesize=letter,leftMargin=43,rightMargin=43,topMargin=36,bottomMargin=36,title="Resume",author=doc["name"])
    made.build([Paragraph(escape(t.upper() if k=="section" else t),styles[k],bulletText="•" if k=="bullet" else None) for k,t in flow(doc)])
    return out.getvalue(),made.page

def docx(doc):
    made = Document()
    page = made.sections[0]
    page.page_width,page.page_height = Inches(8.5),Inches(11)
    page.left_margin = page.right_margin = Inches(.6); page.top_margin = page.bottom_margin = Inches(.5)
    normal = made.styles["Normal"]; normal.font.name = "Calibri"; normal.font.size = Pt(10); normal.paragraph_format.space_after = Pt(0)
    about = made.core_properties; about.author = about.last_modified_by = doc["name"][:250]; about.title = "Resume"; about.comments = ""; about.created = about.modified = datetime.now(timezone.utc)      # not the library's own
    for kind,t in flow(doc):
        if kind=="section": made.add_heading(t,level=2)
        elif kind=="bullet": made.add_paragraph(t,style="List Bullet")
        else:
            run = made.add_paragraph().add_run(t); run.bold = kind in ("name","head")
            if kind=="name": run.font.size = Pt(16)
    out = io.BytesIO(); made.save(out)
    return out.getvalue()
