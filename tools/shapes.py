"""What a private value looks like: shapes, not facts. A name, an employer or a pay figure has none.

private.py looks for them in Git, and Atlas in a ticket before it can become public work (OWNER-01).
"""
import ipaddress, re

MADE_UP = re.compile(r"(^|\.)(example(\.(com|org|net))?|invalid|test|localhost)$|^(noreply\.github|users\.noreply\.github|anthropic|evil|hc-ping)\.com$",re.I)
ADDRESSES = {"192.168.1.50","192.168.7.7"}   # the two made-up ones in the guides and tests
HOME = [ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","100.64.0.0/10")]
# Each starts from little and reaches a bounded way, so that a very long line takes no longer for its length.
EMAIL = re.compile(r"(?<=[\w.+-])@((?:[\w-]+\.)+[a-z]{2,})\b",re.I)
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]\d|\d)")
TAILNET = re.compile(r"([\w-]{1,63})\.ts\.net\b",re.I)      # a name of a computer has at most 63 letters
SHAPES = {
    "a Windows user folder": re.compile(r"[a-z]:[\\/]+users[\\/]+(?!public\b|you\b|name\b|example\b|\$|%|<)\w",re.I),
    "a link to a private chat": re.compile(r"(?:claude\.ai/(?:code/(?:session_|project/)|chat/|share/)|chatgpt\.com/(?:c|share)/)\w{12,}"),
    "a private Google link": re.compile(r"(?:docs|drive)\.google\.com/(?:(?!(?:(?<=docs)|(?<=drive))\.google\.com/)[^\s\"'<>)])*?[\w-]{25}"),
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
