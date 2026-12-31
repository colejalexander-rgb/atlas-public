"""Join the page. index.html is its frame, page/style and page/script hold its parts, and page/libraries.json names code from elsewhere.

The browser still gets one style block and one script, in the order of the file names, so app.py can name that script by its hash.
page_parts.cjs does the same for the checks that run in Node."""
import json
from pathlib import Path

HERE = Path(__file__).parent

def parts(folder,kind):
    """Three figures and a name, such as 210-finance.js. Later parts may use what earlier ones set up."""
    return [p.read_text(encoding="utf-8") for p in sorted((HERE/"page"/folder).glob(f"[0-9][0-9][0-9]-*.{kind}"))]

def joined():
    named = json.loads((HERE/"page/libraries.json").read_text(encoding="utf-8"))
    libraries = [(HERE/name).read_text(encoding="utf-8")+"\n" for name in named]
    page = (HERE/"index.html").read_text(encoding="utf-8")
    for mark,texts in (("/*STYLE*/\n",parts("style","css")),("/*SCRIPT*/\n",libraries+parts("script","js"))):
        before,after = page.split(mark)      # fails unless the mark is there exactly once
        page = before+"".join(texts)+after
    return page
