"""Refuse text that looks like it carries a credential, so shared notes do not collect them (roadmap F1). In what an agent hands in, leave out the line.

A backstop, not a scanner: it catches the obvious shapes. Raw records and chat dumps still need a human to keep out.
Every step reads forward only, or a bounded distance, so long hostile text cannot make it slow.
"""
import re
from bisect import bisect_right

SHAPES = tuple(map(re.compile,(r"-----BEGIN [A-Z ]*PRIVATE KEY( BLOCK)?-----",
    r"\b(sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|A[KS]IA[0-9A-Z]{16}|xox[abprs]-[A-Za-z0-9-]{10,})",
    r"(?i)(?<![A-Za-z0-9])bearer\s+[A-Za-z0-9._~+/=-]{20,}",
    r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}",
    r"AIza[0-9A-Za-z_-]{35}",
    # Keys that name their service: Stripe, GitLab, Hugging Face, npm, Google, DigitalOcean, age and Telegram.
    r"\b([rs]k_(live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9+/]{20,}|glpat-[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{30,}|npm_[A-Za-z0-9]{36}|GOCSPX-[A-Za-z0-9_-]{20,}|dop_v1_[a-f0-9]{64}|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}|hv[sbr]\.[A-Za-z0-9_-]{20,}|AGE-SECRET-KEY-1[0-9A-Z]{50,}|[0-9]{8,10}:AA[A-Za-z0-9_-]{33})",
    # Addresses that let anyone who holds them post or sign in.
    r"hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]{20,}|discord(app)?\.com/api/webhooks/[0-9]+/[A-Za-z0-9_-]{50,}|://[^\s/:@]{1,64}:[^\s/@]{6,200}@",
    r"(?i)authorization[\"']?:\s{0,5}basic\s{1,5}[A-Za-z0-9+/]{8,}")))

# A name, then what may stand between it and its value: Markdown marks, spaces and a separator.
NAME = re.compile(r"[A-Za-z0-9_-]+")
PART = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+")
KIND = re.compile(r"(password|passwd|passcode|passphrase|secret|token|apikey|recoverykey)(s?)$")
# token_count, secret_scan and password_manager name something about a credential, not the credential.
ABOUT = {"count","counts","usage","used","total","totals","limit","limits","budget","scan","scans","scanner","scanning","type","types","manager","policy","handling","length","size","age","expiry","rotation","file","path","source"}
GIVEN = re.compile(r"[\s`*_\"'\]]*+(:=|=>|->|==?|:|\|)[ \t`*_]*+\s*+[`*_]*+(?:([\"'“‘])([^\s\"'”’][^\"'”’\n]{0,200})|([^\s\"'|]{1,300}))")
SAID = re.compile(r"[`*_\"']*+\s++(?:is|was|are)\s++(?:(?:now|set\s++to)\s++)?(\S{1,300})",re.I)
NEXT = re.compile(r"[ \t`*_\"']++([A-Za-z0-9_-]{20,300})")

# Values that hold letters and digits and are still ordinary: amounts, dates, issue IDs, addresses and file names.
ORDINARY = re.compile(r"[~<>]?[0-9][0-9.,_]*[A-Za-z]{0,8}(/[a-z]+)?|[0-9]{4}-[0-9]{2}-[0-9]{2}\S*|[A-Z]+-[0-9]+[a-z]?|(https?:/)?/\S*|\S*\.(md|py|js|json|html|ps1|sh|ya?ml|toml|txt|csv|pdf|db|env|log)")
MEASURE = re.compile(r"[0-9]+-?(character|char|byte|bit|digit|letter|word|minute|hour|day)s?\S*|sha-?[0-9]+\S*|base64\S*",re.I)

LINK = re.compile(r"(?:https?://|\b(?:docs|drive)\.google\.com/)(?![^\s/]*@)[^\s|<>()\"'`]+")
UUID = re.compile(r"(?i)[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
LONG = re.compile(r"[A-Za-z0-9_-]{40,}")
# Where upper case, lower case and digits meet, except a capital that starts a word.
MIX = re.compile(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[0-9])(?=[A-Za-z])|(?<=[A-Z])(?=[0-9])")

def three(s): return all(re.search(kind,s) for kind in ("[a-z]","[A-Z]","[0-9]"))
def mixed(s): return len(s)>=8 and bool(re.search("[A-Za-z]",s) and re.search("[0-9]",s)) and not ORDINARY.fullmatch(s) and not MEASURE.fullmatch(s)
def bare(s):
    """A long random run. File and branch names have words in them, commits and digests have one case."""
    words = [w for w in re.split("[-_]",UUID.sub("",s)) if not re.fullmatch("[0-9a-f]{8,}",w)]
    return three(s) and 4*sum(len(MIX.findall(w)) for w in words)>=max(40,sum(map(len,words)))

def named(text,name):
    """How sure a name is: 'one' names a credential, 'maybe' is a plural or a *_PASS, None is neither."""
    parts = PART.findall(name[0]); low = [p.lower() for p in parts]
    if low and low[0] in ("key","keys") and (before := re.search(r"(?i)\b(api|recovery) $",text[max(0,name.start()-10):name.start()])): low[0] = before[1].lower()+low[0]
    for n in range(len(low)-1,0,-1):
        if low[n] in ("key","keys") and low[n-1] in ("api","recovery"): low[n-1:n+1] = [low[n-1]+low[n]]
    found = [KIND.search(w) for n,w in enumerate(low) if n+1==len(low) or low[n+1] not in ABOUT]
    if found := [k for k in found if k]: return "maybe" if all(k[2] for k in found) else "one"
    last = parts[-1] if parts else ""
    if last=="PWD" or last.lower()=="pass" and len(parts)>1 or re.fullmatch("[A-Z]+PASS",last) and last not in ("BYPASS","COMPASS"): return "maybe"

def labelled(text):
    for name in NAME.finditer(text):
        if not re.search("(?i)pass|pwd|secret|token|key",name[0]) or not (sure := named(text,name)): continue
        if got := GIVEN.match(text,name.end()):
            value = got[3] or got[4].rstrip("`*_.,;)")
            if sure=="maybe" and not got[3]: value = re.split("[,;)}]",value)[0]
            # A table cell may hold any words, so there and after an unsure name the value must look like a credential.
            if mixed(value) or sure=="one" and got[1]!="|" and len(value)>=6 or got[3] and got[1]=="=" and len(value)>=6: return True
        if got := SAID.match(text,name.end()):
            value = got[1].strip("`*_\"'.,;:!?()")
            if sure=="one" and len(value)>=6 and re.search("[0-9@#$%^&*!]",value) and not MEASURE.fullmatch(value) or mixed(value): return True
        if (got := NEXT.match(text,name.end())) and (three(got[1]) and mixed(got[1]) or re.fullmatch("(?i)[0-9a-f]{32,}",got[1])): return True
    return False

def secret(text):
    return any(shape.search(text) for shape in SHAPES) or labelled(text) or any(bare(run[0]) for run in LONG.finditer(LINK.sub(" ",text)))
def hidden(text):
    """secret(), also behind colours, invisible characters and JSON's escapes. For short words that a program wrote."""
    return any(map(secret,forms(text)))

# What an agent hands in. Code and program output talk about tokens and hold long digests all the time, so secret() would stop most of
# them. These rules want a known shape, or a sure name with a plain value of letters and digits. A long random run without a name gets through.
COLOUR = re.compile(r"\x1b\[[0-9;?]{0,20}[@-~]")
ESCAPE = re.compile(r"\\{1,8}(?:([nrt])|u([0-9a-fA-F]{4})|([\"'/]))")
def forms(text):
    """A text as it stands and as a person would see it. A colour code may stand between two words or inside one."""
    plain = ESCAPE.sub(lambda m:"\n" if m[1] else chr(int(m[2],16)) if m[2] else m[3],text) if "\\" in text else text
    return {text,*("".join(x for x in COLOUR.sub(gap,plain) if x.isprintable() or x in "\n\t") for gap in ("", " "))}
QUOTED = re.compile(r"[\s\"'\]]*+(?::[ \t]*+[A-Za-z_][\w.\[\]|]{0,60}[ \t]*+)?(?::=|=>|==?|:|=)\s*+[bBrRuU]{0,2}([\"'])([^\"'\n]{1,200})\1")
UNQUOTED = re.compile(r"[ \t\"'`*]*+(?:=>|=(?!=)|:=?)[ \t]*+([^\s\"'|,;]{1,300})")
FLAG = re.compile(r"[\"']?(?:,\s*+|\s++)[\"']?([^\s\"',]{1,300})")
TAGGED = re.compile(r">([^\s<]{1,200})</")
CODE = re.compile(r"[()\[\]{}<>$.%\\]"); FILLED = re.compile(r"[\s(){}<>]|%[sd]|\$[({]")
# A value that names another credential, a type or a placeholder is none itself.
OTHER = re.compile(r"(?i)[a-z_-]*(password|passwd|token|secret|key|change-?me)[a-z_-]*[0-9]{0,2}|Uint[0-9]+Array")
CAMEL = re.compile(r"[a-z]+([A-Z][a-z]+)+[0-9]?")
EXAMPLE = re.compile(r"(?i)://[^\s/:@]{1,64}:(password|passwd|pass|secret|changeme|\$\{?\w{1,40}\}?|<[^\s<>]{1,40}>)@")
def leak(line):
    """Whether one line of code or output looks like it holds a secret. A private key is cover()'s work, as it needs the lines around it."""
    return any(any(shape.search(x) for shape in SHAPES[1:]) or any(map(plain,NAME.finditer(x))) for x in (EXAMPLE.sub("://",x) for x in forms(line)))
def plain(name):
    text,end = name.string,name.end()
    if not re.search("(?i)pass|pwd|secret|token|key",name[0]) or re.search("(?i)(name|ur[il])$",name[0]) or not named(text,name): return False
    if got := QUOTED.match(text,end): return mixed(got[2]) and not FILLED.search(got[2])
    got = UNQUOTED.match(text,end) or TAGGED.match(text,end) or name[0].startswith("--") and FLAG.match(text,end)
    return bool(got) and mixed(value := got[1].rstrip("`*_.")) and not CODE.search(value) and not OTHER.fullmatch(value) and not CAMEL.fullmatch(value)

KEY = re.compile(r"-----(BEGIN|END) [A-Z ]{0,40}PRIVATE KEY(?: BLOCK)?-----")
BASE64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/="
BODY = re.compile(r"[-+ ]?\s*+[A-Za-z0-9+/=]*\s*")
LONGEST = 120      # lines from the first to the last line of a private key
def run(line):
    """The stretch of a key's body that a line ends in, whatever stands before it, such as a line number or a quote."""
    line = line.rstrip("\"'+,;)\\ \t\r\n"); body = line[len(line.rstrip(BASE64)):]
    return body if len(body)>=16 else ""
def solid(line): return bool(re.search("[0-9]",run(line)))      # a long word has no digits, a key's body has
def keys(lines):
    """The lines of every private key. Its body has no shape of its own, and its first or last line may have been cut away."""
    marks = [(n,seen,x) for n,line in enumerate(lines) if "PRIVATE" in line for x in [min(forms(line)-{line} or {line},key=len)] if (seen := KEY.findall(x))]
    went,ends = set(),[n for n,seen,_ in marks if seen[0]=="END"]
    seen_as = {}      # a line is looked at once, however many marks stand near it
    def look(n):
        """Whether a line ends in a stretch of a key, whether that has digits, and whether the line may stand in a key at all."""
        if n not in seen_as:
            x = min(forms(lines[n]),key=len); body = bool(run(x)); seen_as[n] = body,solid(x),body or bool(BODY.fullmatch(x) or re.search(r"(Proc-Type|DEK-Info|Version|Comment): ",x))
        return seen_as[n]
    for n,seen,x in marks:
        if len(seen)>1 or seen[0]=="BEGIN" and any(map(solid,x[KEY.search(x).end():].split("\n"))): went.add(n) if any(map(solid,re.split(r"\n|-----",x))) else None; continue
        if n in went: continue
        if seen[0]=="BEGIN" and (at := bisect_right(ends,n))<len(ends) and (end := ends[at])<=n+LONGEST:
            if any(look(k)[1] for k in range(n+1,end)) and 2*sum(look(k)[0] for k in range(n+1,end))>=end-n-1: went |= set(range(n,end+1)); continue
        step,k = (1 if seen[0]=="BEGIN" else -1),n
        while 0<=k+step<len(lines) and abs(k+step-n)<=LONGEST and look(k+step)[2]: k += step
        some = range(min(n,k),max(n,k)+1)
        if any(look(i)[1] for i in some if i!=n): went |= set(some)
    return went
LEAKED = "The change adds what looks like a password, token or key, so it cannot pass. The line was left out"
HIDDEN,MORE = "[Left out: this line looked like it holds a password, token or key]","[Left out]"
def cover(text,diff=False):
    """Code or output without the lines that look like they hold a secret, and the numbers of those lines. A diff keeps the mark in front of them."""
    lines = text.split("\n"); went = keys(lines)|{n for n,line in enumerate(lines) if leak(line)}
    return "\n".join((line[:1] if diff and line[:1] in ("+","-"," ") else "")+(MORE if n-1 in went else HIDDEN) if n in went else line for n,line in enumerate(lines)),went
def adds(diff,went):
    """Whether one of these lines of a diff is new. Only a removed line, one that was there before and the heading of a part are not, nor is the nothing after the last line break."""
    part = False
    for n,line in enumerate(diff.split("\n")):
        if line.startswith("diff "): part = False
        elif line.startswith("@@ "): part = True; continue
        if n in went and line and not (part and line.startswith(("-"," "))): return True
    return False
def same(diff,stored):
    """Whether a stored diff is this one, whole or as cover() leaves it. Nothing else may be called left out. If these rules change, a covered diff no longer fits and its job is done again."""
    diff,stored = diff.strip(),stored.strip(); left,went = cover(diff,diff=True)
    return stored==diff or stored==left.strip() and not adds(diff,went)
# For a file that is about to leave for somebody else. A false alarm costs a question, and a miss cannot be taken back.
BELOW = re.compile(r"[\"'\]]*+[ \t]*+(?::=|=>|:|=)[ \t]*+[\\(|>+-]{0,3}[ \t]*+\r?\n\s*+[\"'`]?([^\s\"'`,;]{6,300})[\"'`]?[ \t,;)]*+(?:\r?\n|$)")
BESIDE = re.compile(r"[ \t\"'`*]*+(?::=|=>|=|:)[ \t]*+([^\s\"',;|]{6,300})[ \t]*+(?:\r?\n|$)")
WORDS = re.compile(r"[\w-]*\w-\w[\w-]*|\S*[@#!&^~?]\S*")      # a plain value that is no name of a variable
SEAM = re.compile(r"[\"'][ \t]{0,20}\+?[ \t]{0,20}[\"']")
HEX = re.compile(r"[0-9a-f]{32,}")      # a digest or a commit, which could run on into the next line
CALLED = re.compile(r"[a-z]+([_-][a-z]+)*[_-]?(password|passwd|token|secret|key)s?",re.I)      # "refresh_token" names one and is none
GIVES = re.compile(r"[\s\"'\]]*+(?::[ \t]*+[A-Za-z_][\w.\[\]|]{0,60}[ \t]*+)?(?::=|=>|==?|:|=)[\s(\[]*+")
PIECE = re.compile(r"[bBrRuUfF]{0,2}(?:([\"'])([^\"'\n]{1,200})\1|`([^`\n]{1,200})`)[ \t]*+\+?\s*+")
def quoted(text,at):
    """The words in quotes that a name is given, put together when they come in pieces, or None."""
    if not (got := GIVES.match(text,at)): return None
    said,at = "",got.end()
    while len(said)<300 and (got := PIECE.match(text,at)): said += got[2] or got[3]; at = got.end()
    return said or None
SETTINGS = (".env",".yaml",".yml",".toml",".ini",".cfg",".conf",".properties",".txt",".md")
def strict(text,path=""):
    """The first line of a file that may hold a secret, or None. Beside leak()'s rules it takes any words in quotes given to a password,
    token or key, a value on the line below, a long random run without a name, and one that is spread over lines or pieces.
    A plain value without quotes counts in a file of settings or notes, and in code when no variable could be called that.
    What still passes: plain words without quotes in code, a value handed to a function, and a short or wordy one that nothing names."""
    first = min(cover(text)[1],default=None); found = [] if first is None else [first]
    at = lambda place:text.count("\n",0,place)
    config = path.lower().endswith(SETTINGS) or "." not in path.rsplit("/",1)[-1].lstrip(".")
    for name in NAME.finditer(text):
        if not re.search("(?i)pass|pwd|secret|token|key",name[0]) or not named(text,name): continue
        end = name.end()
        if (words := quoted(text,end)): bad = len(words)>=6 and not re.search(r"[{<]|%[sd]|\$\(",words) and not CALLED.fullmatch(words)
        elif (got := BELOW.match(text,end) or BESIDE.match(text,end)): bad = not CODE.search(got[1]) and not CALLED.fullmatch(got[1]) and (config or got.re is BELOW or bool(WORDS.fullmatch(got[1])))
        else: continue
        if bad: found.append(at(name.start())); break
    lines = [SEAM.sub("",line).strip(" \t\r\"'`\\+#/*(),;") for line in text.split("\n")]; joined,starts,n = "".join(lines),[],0
    for line in lines: starts.append(n); n += len(line)
    for body,place in ((text,at),(joined,lambda p:bisect_right(starts,p)-1)):
        found += [place(m.start()) for shape in SHAPES[1:] if (m := shape.search(EXAMPLE.sub(lambda x:"."*len(x[0]),body)))]
        found += [place(m.start()) for m in LONG.finditer(HEX.sub(lambda x:" "*len(x[0]),LINK.sub(lambda x:" "*len(x[0]),body))) if bare(m[0])][:1]
    return min(found)+1 if found else None
def tidy(text):
    """One line without control or invisible characters, as an agent gets it."""
    return " ".join(visible(text).split())
def visible(text): return "".join(x if x.isprintable() else " " for x in text)
MESSAGE = "This looks like it holds a password, token or key. Remove it and keep it in the password manager"

if __name__=="__main__":      # isolated.py searches a change this way
    import json, sys
    change = sys.stdin.buffer.read().decode(); left,went = cover(change,diff=True); print(json.dumps([left,adds(change,went)]))
