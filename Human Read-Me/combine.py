"""Join the pages of this folder into Complete-Guide.md and Complete-Guide.html. Edit the pages, never the joined files.

  python combine.py          say whether the joined files are out of date. Exit code 1 if they are
  python combine.py --write  build both again. Needs: python -m pip install markdown
"""
import base64, hashlib, html, re, sys
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"process"))
from dates import day, shown as date_line
REPO = "https://github.com/colejalexander-rgb/atlas-public/blob/main/"
LINK = re.compile(r"(\]\()([^)\s]+)(\))")
DIAGRAM = re.compile(r"```mermaid\n(.*?)```",re.S)
# The picture of the diagram for the web page, and the diagram text it was drawn from.
DRAWN = HERE/"images"/"atlas-map.svg"


def pages():
    return [HERE/"README.md",*sorted(HERE.glob("[0-9]-*.md"))]


def slug(heading):
    """The name GitHub gives a heading."""
    heading = re.sub(r"\[([^\]]*)\]\([^)]*\)",r"\1",heading)
    return re.sub(r"[^\w\- ]","",re.sub(r"[`*]","",heading).strip().lower()).replace(" ","-")


def sections():
    """The whole guide in parts: the top with the contents, then each page. Each is its name, its Markdown with links between
    pages turned into links inside the guide, and the names its headings have there, which other pages can change."""
    seen,places,parts = {},{},[]
    def name(heading):
        base = slug(heading); n = seen.get(base,0); seen[base] = n+1
        return f"{base}-{n}" if n else base
    name("The complete Atlas guide"); name("Contents")
    for page in pages():
        text = re.sub(r"<!-- separate pages only -->.*?<!-- end -->\n*","",page.read_text("utf8"),flags=re.S)
        number = page.name[0] if page.name[0].isdigit() else None
        lines,local,fenced,title,heads = [],{},False,None,[]
        for line in text.splitlines():
            if line.startswith("```"): fenced = not fenced
            m = None if fenced else re.match(r"(#+) (.+)",line)
            if m:
                shown = m[2]
                if title is None: shown = title = f"{number}. {m[2]}" if number else "Start here"
                own = slug(m[2]); n = local.get(own,0); local[own] = n+1
                there = name(shown); heads.append(there)
                places[page.name,f"{own}-{n}" if n else own] = there
                places.setdefault((page.name,""),there)
                line = f"#{m[1]} {shown}"
            lines.append(line)
        parts.append((page,title,"\n".join(lines).strip(),heads))
    def body(page,text):
        def link(m):
            path,_,anchor = m[2].partition("#")
            target = unquote(path) or page.name
            if re.match(r"\w+:",m[2]) or not (HERE/target).resolve().parent==HERE or not target.endswith(".md"): return m[0]
            return f"{m[1]}#{places[target,anchor]}{m[3]}"
        return LINK.sub(link,text)
    contents = "\n".join(f"- [{title}](#{places[page.name,'']})" for page,title,*_ in parts)
    newest = max((d for p in pages() if (d := day(p.read_text("utf8")))),default=None)
    top = ("# The complete Atlas guide\n\n"+(f"{date_line(newest)}\n\n" if newest else "")+"All the Human Read-Me pages in one file.\n\n"
           "<!-- Built by combine.py. Edit the separate pages, then run: python combine.py --write -->\n\n"
           f"## Contents\n\n{contents}")
    return [("Contents",top,[])]+[(page.name,body(page,text),heads) for page,_,text,heads in parts]


def joined(marked=False):
    """The Markdown of the whole guide. Marked, a comment before each part says which one starts."""
    out = [(f"<!-- part {name} -->\n\n" if marked else "")+text for name,text,_ in sections()]
    return out[0]+"\n\n"+"\n\n---\n\n".join(out[1:])+"\n"


# In the web page each part starts with a mark of its own, so that changes to two pages on two branches merge.
# It holds what the part was made from and what was made, so an old part and one edited by hand both show.
PART = re.compile(r"(?m)^<!-- part (\S+)(?: from ([0-9a-f]{64}) made ([0-9a-f]{64}))? -->\n")
def digest(text): return hashlib.sha256(text.encode()).hexdigest()
def source(text,heads): return digest("\n".join([text,*heads]))


def tools():
    """Changes when a picture or this file changes. The last line of the web page."""
    h = hashlib.sha256()
    for p in [*sorted((HERE/"images").iterdir()),Path(__file__)]: h.update(p.name.encode()+b"\0"+p.read_bytes().replace(b"\r\n",b"\n"))
    return f"<!-- made with combine.py and the pictures {h.hexdigest()} -->\n"


STYLE = """
:root{color-scheme:light dark;--bg:#f6f7f2;--card:#fff;--ink:#1b2b27;--soft:#55665f;--line:#d9dfd8;--accent:#17614f;--code:#edf1eb}
@media (prefers-color-scheme:dark){:root{--bg:#111917;--card:#18221f;--ink:#e6ede9;--soft:#a5b4ad;--line:#30403a;--accent:#8fd3bd;--code:#22302b}}
*{box-sizing:border-box}html{scroll-padding-top:1rem}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:46rem;margin:0 auto;padding:2.5rem 1.25rem 5rem;overflow-wrap:break-word}
h1{font-size:2.1rem;line-height:1.2;margin:0 0 .5rem}
h2{font-size:1.65rem;line-height:1.25;margin:3.5rem 0 1rem}h3{font-size:1.25rem;margin:2.2rem 0 .6rem}h4{font-size:1.05rem;margin:1.6rem 0 .4rem}h5{font-size:1rem;margin:1.4rem 0 .4rem}
#contents{font-size:1.1rem;margin-top:2rem}
a{color:var(--accent)}hr{border:0;border-top:1px solid var(--line);margin:3.5rem 0 0}
.wide{overflow-x:auto;margin:1rem 0}table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{text-align:left;vertical-align:top;padding:.55rem .7rem;border-bottom:1px solid var(--line);min-width:6.5rem}th{color:var(--soft)}
pre{background:var(--code);padding:.9rem 1rem;border-radius:8px;overflow-x:auto;font-size:.88rem}
code{background:var(--code);border-radius:4px;padding:.1em .3em;font-size:.9em}pre code{padding:0;font-size:1em}
blockquote{margin:1rem 0;padding:.2rem 1.1rem;border-left:3px solid var(--accent);background:var(--card)}
img{max-width:100%;height:auto;border:1px solid var(--line);border-radius:10px;background:#fff}
.top{position:fixed;right:1rem;bottom:1rem;background:var(--accent);color:var(--bg);padding:.6rem .9rem;border-radius:8px;text-decoration:none;font-size:.9rem}
@media print{.top{display:none}h2{break-before:page}#contents{break-before:auto}body{background:#fff}}
"""


START = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
         f"<title>The complete Atlas guide</title><style>{STYLE}</style></head>\n<body><main>\n")
END = '</main><a class="top" href="#contents">Contents</a></body></html>\n'


def web():
    """One web page that works without a connection: the pictures are inside it."""
    import markdown
    text = joined(marked=True)
    found = DIAGRAM.search(text)
    if found:
        drawn = re.search(r"source ([0-9a-f]{64})",DRAWN.read_text("utf8"))
        if not drawn or drawn[1]!=hashlib.sha256(found[1].encode()).hexdigest():
            sys.exit(f"The diagram changed. Draw it again and save it as {DRAWN}, with its new source mark.")
        text = DIAGRAM.sub(lambda m:"![A map of the connections. The numbered list below says the same in words.](images/atlas-map.svg)",text)
    # GitHub needs no empty line before a list or a table. This converter does.
    text = re.sub(r"(?m)^((?![-|\d>\s]).+)\n(?=- |\d+\. |\|)",r"\1\n\n",text)
    text = text.replace("- [ ] ","- \u2610 ")
    counts = {}
    def ident(value,_):
        base = slug(html.unescape(value)); n = counts.get(base,0); counts[base] = n+1
        return f"{base}-{n}" if n else base
    page = markdown.markdown(text,extensions=["tables","toc","sane_lists"],tab_length=3,
                             extension_configs={"toc":{"slugify":ident}})
    def outside(m):
        if re.match(r"#|\w+:",m[1]): return m[0]
        path,_,anchor = m[1].partition("#")
        from posixpath import normpath
        return f'href="{REPO}{normpath("Human%20Read-Me/"+path)}{"#"+anchor if anchor else ""}"'
    page = re.sub(r'href="([^"]+)"',outside,page)
    def inside(m):
        p = HERE/m[1]
        kind = "svg+xml" if p.suffix==".svg" else "png"
        return f'src="data:image/{kind};base64,{base64.b64encode(p.read_bytes()).decode()}"'
    page = re.sub(r'src="(images/[^"]+)"',inside,page)
    page = page.replace("<table>",'<div class="wide"><table>').replace("</table>","</table></div>")
    made = PART.split(page+"\n")[1:]   # name, two empty places and the part itself, again and again
    froms = {name:source(text,heads) for name,text,heads in sections()}
    return START+"".join(f"<!-- part {name} from {froms[name]} made {digest(part)} -->\n{part}" for name,part in zip(made[::4],made[3::4]))+END+tools()


def current(page):
    """Whether this web page holds every part, in order, made from today's text and unchanged since."""
    end = END+tools()
    if not page.startswith(START) or not page.endswith(end): return False
    before,*made = PART.split(page[len(START):-len(end)])
    return not before and list(zip(made[::4],made[1::4],made[2::4]))==[
        (name,source(text,heads),digest(part)) for (name,text,heads),part in zip(sections(),made[3::4])] and len(made)==4*len(sections())


def outdated():
    """What must be built again. Needs nothing beyond Python."""
    md,page = HERE/"Complete-Guide.md",HERE/"Complete-Guide.html"
    stale = [p.name for p,right in ((md,lambda t:t==joined()),(page,current)) if not p.is_file() or not right(p.read_text("utf8"))]
    return [f"Human Read-Me/{n} is out of date. Run python combine.py --write in that folder" for n in stale]


if __name__=="__main__":
    if sys.argv[1:]==["--write"]:
        (HERE/"Complete-Guide.md").write_text(joined(),"utf8",newline="\n")
        (HERE/"Complete-Guide.html").write_text(web(),"utf8",newline="\n")
    elif sys.argv[1:]: sys.exit(__doc__)
    if late := outdated(): sys.exit("\n".join(late))
    print("The joined guide is up to date")
