"""Which words of a draft claim something that the lines it rests on do not say (JOB-24).

It compares words and not meaning, so it finds an invented number, name, tool or certificate, and never proves that a sentence is
true. A false alarm costs the owner a look, and a miss could end up in an application, so it rather marks too much.
"""
import re
from adapters.jobsearch.rating import has

WORD = re.compile(r"[^\W_](?:[\w'’.+#/&-]*[\w+#])?")
NUMBERS = {w:str(n) for n,w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
NUMBERS |= dict(twenty="20",thirty="30",forty="40",fifty="50",sixty="60",seventy="70",eighty="80",ninety="90",hundred="100",hundreds="100",thousand="1000",thousands="1000",million="1000000",millions="1000000",
    once="1",twice="2",dozen="12",dozens="12",half="50%",double="2",doubled="2",triple="3",tripled="3")
QUIET = {"one","once"}      # said too often without counting anything
AMOUNT = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:%|percent\b|k\b)?",re.I)
# A degree, certificate or licence, and what stands for one.
PAPERS = re.compile(r"(?i)\b(degrees?|bachelor\S*|master'?s|doctorate|ph\.?d|mba|cpa|diploma|graduat\w*|certif\w*|licen[sc]e[ds]?|accredited|credential\w*|clearance|fluent\w*|bilingual)(?!\w)")
# Words that make more of the same work.
MORE = re.compile(r"(?i)\b(led|leads?|leading|leader\w*|manag(?:ed?|es|ing|er|ement)|supervis\w+|head(?:ed|ing)|own(?:ed|ership)|direct(?:ed|ing)|oversaw|oversee\w*|architect\w*|design(?:ed|ing)|built|build(?:ing)?|creat(?:ed|ing)|develop(?:ed|ing)|"
    r"launch\w+|found(?:ed|er)|resolv\w+|solv(?:ed|ing)|improv\w+|increas\w+|reduc\w+|cut|sav(?:ed|ing)s?|grew|deliver\w+|implement\w+|automat\w+|train(?:ed|ing)|mentor\w*|coach\w*|expert\w*|advanced|extensive\w*|proficien\w+|senior|award\w*|"
    r"all|every|always|never|entire|single-handed\w*|successful\w*|daily|years?|months?)(?!\w)")
PLAIN = set("a an the and or but of to in on at by for from with as is are was were be been i we my our me us it its this that these those which who so also not no do did have has had will would can could into over than then there their them they you your".split())

def fold(text): return text.replace("’","'").replace("‑","-").casefold()
def amounts(text):
    """Every number a text gives, in one way of writing."""
    found = set()
    for m in AMOUNT.finditer(text):
        n = re.sub(r"\s","",m[0].lower()).replace(",","").replace("percent","%"); body = n.rstrip("%k")
        if "." in body: body = body.rstrip("0").rstrip(".")
        found.add(str(int(body)*1000) if n.endswith("k") and body.isdigit() else body+("%" if n.endswith("%") else ""))
    return found
def spelled(text):
    """(word, the number it stands for) of every number written as a word."""
    return [(w,NUMBERS[f]) for w in re.findall(r"[A-Za-z]+",text) if (f := w.lower()) in NUMBERS and f not in QUIET]
def words(text): return [w.group() for w in WORD.finditer(text)]
def names(text):
    """The words that look like a name or a tool: a capital inside a sentence, or a capital, digit or sign inside the word."""
    found = []
    for m in WORD.finditer(text):
        w = m.group(); before = text[:m.start()].rstrip(" \t\"'“‘(*-–•")
        first = not before or before[-1] in ".!?:\n"
        odd = bool(re.search(r"[A-Z].*[A-Z]|[a-z][A-Z]|[+#]|[A-Za-z]\d|\d[A-Za-z]",w))
        if odd or w[0].isupper() and not first: found.append(w)
    return [w for w in found if w not in ("I","I'm","I've","I'd","I'll")]
def stem(word):
    word = re.sub(r"'s?$","",fold(word))
    return re.sub(r"(?<=\w{3})(ing|ed|es|s)$","",word)
def added(text,source):
    """The words of a text that its source does not have, in order, without the small ones and other forms of the same word."""
    held = {stem(w) for w in words(source)}
    return list(dict.fromkeys(w for w in words(text) if fold(w) not in PLAIN and stem(w) not in held))

def unsupported(text,source,also="",skills=(),theirs=()):
    """What a text claims that its source does not say, as [(kind, word)], each once and in the order of the kinds.

    also: words that are no claim about the person, such as the employer's name. skills: terms that count as a tool wherever they stand.
    theirs: names the posting uses, which count at the start of a sentence too.
    """
    out,held,free = [],fold(source),fold(also)
    known = amounts(source)|{n for _,n in spelled(source)}
    for n in sorted(amounts(text)-known-amounts(also)): out.append(("number",n))
    for w,n in spelled(text):
        if n not in known and fold(w) not in held.split(): out.append(("number",w))
    mine = {stem(w) for w in words(source)}|{stem(w) for w in words(also)}
    for w in names(text):
        if stem(w) not in mine and w.lower() not in NUMBERS and not w[0].isdigit(): out.append(("name",w))
    for w in words(text):
        if w in theirs and stem(w) not in mine and fold(w) not in PLAIN: out.append(("name",w))
    for t in skills:
        if has(text,t) and not has(held,t) and not has(free,t): out.append(("name",t))
    for m in PAPERS.finditer(text):
        if stem(m[0]) not in {stem(x[0]) for x in PAPERS.finditer(source)}: out.append(("paper",m[0]))
    said = {stem(w) for w in words(source)}
    for m in MORE.finditer(text):
        if stem(m[0]) not in said: out.append(("more",m[0]))
    seen,kept = set(),[]
    for kind,w in out:
        if (f := fold(w)) not in seen: seen.add(f); kept.append((kind,w))
    return kept

# What the owner alone answers. It is never sent, and only an answer saved for the very same question fills it in.
SENSITIVE = re.compile(r"""(?ix)\b(?:salar\w*|compensation|wages?|remunerat\w*|(?:pay|hourly)\ (?:rate|range|expect\w*|requir\w*|do\b)|(?:desired|expected|current|what|minimum|target)\ (?:\w+\ )?(?:pay|rate|earnings?)|rate\ of\ pay|how\ much
    |sponsor\w*|visa|citizen\w*|immigra\w*|permanent\ resident|green\ card|work\ (?:permit|authori[sz]ation|eligib\w*)|(?:authori[sz]ed|eligible|allowed|permitted|entitled|(?:legal\ )?right)\ to\ (?:legally\ )?work|legally|i-?9
    |disab\w*|accommodat\w*|medical\w*|health|pregnan\w*|impairment|veterans?|military|armed\ forces
    |rac(?:e|ial)|ethnic\w*|hispanic|latin\w+|gender\w*|sex\w*|transgender|lgbt\w*|orientation|pronouns?|religio\w*|marital|married|national\ origin|nationality|age|birth\w*|born|how\ old|over\ 18|18\ years
    |crim\w*|convict\w*|felon\w*|misdemeano\w*|arrest\w*|background|drug\w*|credit\ (?:check|history)|social\ security|ssn|passport|driver'?s?\ licen[sc]e
    |fired|terminated|dismissed|laid\ off|non-?compete\w*|restrict\w+)(?!\w)""")
def sensitive(question): return bool(SENSITIVE.search(fold(question)))
def alike(question): return " ".join(re.sub(r"[\W_]+"," ",fold(question)).split())
