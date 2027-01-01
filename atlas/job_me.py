"""The owner's own facts for applications, and the contact details taken out of whatever is sent to an AI (JOB-24)."""
import json, re, unicodedata
from advisors import clean
from claims import PLAIN

LEFT = "[left out]"   # stands where a contact detail was
NOBODY = dict(name="",contact=[],resumes=[],facts="")
def me(c):
    row = c.execute("SELECT revision,data FROM job_me").fetchone()
    return dict(revision=row[0],**json.loads(row[1])) if row else dict(revision=0,**NOBODY)

def named(m):
    """Whether the owner's name is filled in, so that it can be taken out."""
    return bool(re.search(LETTER,same(m["name"])))

GAP = r"[^\S\n]{0,3}[-.‐-―−/]?[^\S\n]{0,3}"
EXTRA = r"(?:[^\S\n]?(?:x|ext\.?|#)[^\S\n]?\d{1,6})?(?![^\W_])"
PHONE = re.compile(rf"(?<![^\W_])(?<!\$)(?:\+?\d{{1,3}}{GAP})?(?:\(\d{{3}}\)|\d{{3}}){GAP}\d{{3}}{GAP}\d{{4}}{EXTRA}|(?<![^\W_])\+\d(?:{GAP}\(?\d\)?){{8,14}}{EXTRA}",re.I)
MAIL = re.compile(r"[^\s@<>()\[\],;:]{1,64}\s?(?:@|\[at\]|\(at\))\s?[^\s@<>()\[\],;:]{1,255}",re.I)
LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:[\w-]{1,63}\.){1,4}(?:(?:com|org|net|io|dev|me|edu|info|ai|app|co|us|tech|site|online|xyz|design|cv|blog|gg|ly|studio)(?:/\S*)?|[a-z]{2,24}/\S+)(?!\w)",re.I)
TOOL = re.compile(r"(?:(?:asp|ado|vb)\.net|(?:socket|draw)\.io|(?:amazon|booking|monday)\.com|python\.org|power\.bi|[\w-]+\.html?|[\w-]+\.(?:js|ts|py))(?![\w.])",re.I)      # written like an address, and none
LETTER = r"[^\W\d_]"
GLUED = re.compile("[\ufb00-\ufb06\uff01-\uff5e]")      # letters that a PDF joins into one, such as ffi, and wide ones
def same(text):
    """One way to write each letter, and none that nobody sees. A name or number that a PDF cut in two with those is whole again."""
    return unicodedata.normalize("NFC",GLUED.sub(lambda x:unicodedata.normalize("NFKC",x[0]),clean(text)))
def without(text,m):
    """A text of the owner's without the contact details they listed, and without anything that looks like one."""
    text,name = same(text),same(m["name"])      # before anything is looked for
    gone = lambda x:"\n".join([LEFT]*(x[0].count("\n")+1))      # a line stays a line
    for listed in sorted([name,*map(same,m["contact"])],key=len,reverse=True):
        # A name may have a middle initial that the owner did not list, and may stand between underscores.
        between = r"(?:[\W_]{1,20}[a-z]\.?(?=[\W_]))?[\W_]{0,20}" if listed==name else r"[\W_]{0,20}"
        if parts := re.findall(r"[^\W_]+",listed): text = re.sub(rf"(?<!{LETTER})"+between.join(map(re.escape,parts))+rf"(?!{LETTER})",gone,text,flags=re.I)
    # The parts of a name stand alone too, such as in a file name or a heading.
    for part in re.findall(rf"{LETTER}{{2,}}",name):
        if part.casefold() not in PLAIN: text = re.sub(rf"(?<!{LETTER})(?:{re.escape(part)}|{re.escape(part.capitalize())}|{re.escape(part.upper())})(?!{LETTER})",LEFT,text)
    text = MAIL.sub(LEFT,text); text = LINK.sub(lambda x:x[0] if TOOL.match(x[0]) else LEFT,text); text = PHONE.sub(LEFT,text)
    left = re.escape(LEFT); text = re.sub(rf"{left}[^\S\n]{{1,9}}[A-Z]\.?[^\S\n]{{1,9}}{left}",LEFT,text)
    return re.sub(rf"(?:{left}[ \t,|·•/_-]{{0,9}})+{left}",LEFT,text)
