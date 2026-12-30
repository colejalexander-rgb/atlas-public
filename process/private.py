"""Refuse text that looks private before it reaches Git. Atlas is meant to be readable by anyone.

  python process/private.py    list what looks private. Exit code 1 if anything does

It knows shapes, not facts: a name, an employer or a pay figure passes. To check those too, keep a private file
outside this repository with one word or phrase per line and name it in ATLAS_PRIVATE_WORDS. Matches are reported
by line number only, so the words are never printed.
"""
import ipaddress, os, re, sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from copies import ROOT, files

MADE_UP = re.compile(r"(^|\.)(example(\.(com|org|net))?|invalid|test|localhost)$|^(noreply\.github|users\.noreply\.github|anthropic|evil|hc-ping)\.com$",re.I)
ADDRESSES = {"192.168.1.50","192.168.7.7"}   # the two made-up ones in the guides and tests
HOME = [ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","100.64.0.0/10")]
EMAIL = re.compile(r"[\w.+-]+@((?:[\w-]+\.)+[a-z]{2,})\b",re.I)
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]\d|\d)")
TAILNET = re.compile(r"([\w-]+)\.ts\.net\b",re.I)
SHAPES = {
    "a Windows user folder": re.compile(r"[a-z]:[\\/]+users[\\/]+(?!public\b|you\b|name\b|example\b|\$|%|<)\w",re.I),
    "a link to a private chat": re.compile(r"(?:claude\.ai/(?:code/(?:session_|project/)|chat/|share/)|chatgpt\.com/(?:c|share)/)\w{12,}"),
    "a private Google link": re.compile(r"(?:docs|drive)\.google\.com/[^\s\"'<>)]*[\w-]{25,}"),
    "a hardware address": re.compile(r"(?<![\w:-])(?!00[:-]00|aa[:-]bb)(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}(?![\w:-])",re.I),
    "a phone number": re.compile(r"(?<![\w.-])\(?[2-9]\d{2}\)?[ .-][2-9]\d{2}[.-]\d{4}(?![\w.-])"),
}


def home_address(text):
    try: ip = ipaddress.ip_address(text)
    except ValueError: return False
    return text not in ADDRESSES and not text.endswith(".0.0") and any(ip in n for n in HOME)


def reasons(line, words=()):
    """What looks private in one line, without repeating it."""
    out = [name for name,shape in SHAPES.items() if shape.search(line)]
    if any(not MADE_UP.search(m[1]) for m in EMAIL.finditer(line)): out.append("an email address")
    if any(home_address(m[0]) for m in IPV4.finditer(line)): out.append("a home network address")
    if any(m[1].lower() not in ("example","tailnet") for m in TAILNET.finditer(line)): out.append("a Tailscale name")
    low = line.lower()
    if any(re.search(r"(?<!\w)"+re.escape(w)+r"(?!\w)",low) for w in words): out.append("a word from the private list")
    return out


def private_words():
    """The private list. A path that cannot be read stops the check, because passing would be false comfort."""
    path = os.environ.get("ATLAS_PRIVATE_WORDS")
    if not path: return ()
    lines = Path(path).read_text(encoding="utf8").splitlines()
    return tuple(w.strip().lower() for w in lines if w.strip() and not w.startswith("#"))


def found(root=ROOT, words=()):
    out = []
    for path in files(Path(root)):
        if not path.is_file(): continue
        data = path.read_bytes()
        if b"\0" in data: continue   # pictures: look at them yourself
        name = path.relative_to(root).as_posix()
        for why in reasons(name,words): out.append(f"a file name holds {why}")
        for n,line in enumerate(data.decode("utf8",errors="replace").splitlines(),1):
            out += [f"{name}:{n} holds {why}" for why in reasons(line,words)]
    return out


if __name__=="__main__":
    if sys.argv[1:]: sys.exit(__doc__)
    problems = found(words=private_words())
    if not os.environ.get("ATLAS_PRIVATE_WORDS"): print("No private word list was given (ATLAS_PRIVATE_WORDS), so only shapes were checked.",file=sys.stderr)
    print("\n".join(problems) or "Nothing looks private. Names, employers, pay and pictures still need your eyes")
    sys.exit(bool(problems))
