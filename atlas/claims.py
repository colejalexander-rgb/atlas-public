"""Which words of a draft claim something that the lines it rests on do not say (JOB-24).

It compares words and not meaning, so it finds an invented number, name, tool or certificate, and never proves that a sentence is
true. A false alarm costs the owner a look, and a miss could end up in an application, so it rather marks too much.
"""
import re
from adapters.jobsearch.rating import has

WORD = re.compile(r"[^\W_](?:[\w'’.+#/&-]*[\w+#])?")
NUMBERS = {w:str(n) for n,w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
NUMBERS |= dict(twenty="20",thirty="30",forty="40",fifty="50",sixty="60",seventy="70",eighty="80",ninety="90",hundred="100",hundreds="100",thousand="1000",thousands="1000",million="1000000",millions="1000000",
    once="1",twice="2",dozen="12",dozens="12",half="50%",decade="10",decades="10",quarter="25%",double="2",doubled="2",triple="3",tripled="3")
QUIET = {"one","once"}      # said too often without counting anything
AMOUNT = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:%|percent\b|k\b)?",re.I)
# A degree, certificate or licence, and what stands for one.
PAPERS = re.compile(r"(?i)\b(degrees?|bachelor\S*|master'?s|doctorate|ph\.?d|mba|cpa|associate's|bar exam|the bar|diploma|graduat\w*|certif\w*|licen[sc]e[ds]?|accredited|credential\w*|clearance|fluent\w*|bilingual)(?!\w)")
# Words that make more of the same work.
MORE = re.compile(r"(?i)\b(led|leads?|leading|leader\w*|manag(?:ed?|es|ing|er|ement)|supervis\w+|head(?:ed|ing)|own(?:ed|ership)|direct(?:ed|ing)|oversaw|oversee\w*|architect\w*|design(?:ed|ing)|built|ran|in charge|spearhead\w*|handled|eliminat\w+|optimi[sz]\w+|transform\w+|won|win|prize|strongest|best(?! (?:regards|wishes))|creat(?:ed|ing)|develop(?:ed|ing)|"
    r"launch\w+|found(?:ed|er)|resolv\w+|solv(?:ed|ing)|improv\w+|increas\w+|reduc\w+|cut|sav(?:ed|ing)s?|grew|deliver\w+|implement\w+|automat\w+|train(?:ed|ing)|mentor\w*|coach\w*|expert\w*|advanced|extensive\w*|proficien\w+|senior|award\w*|"
    r"years of|months of|entire|single-handed\w*|successful\w*)(?!\w)")
SOFT = re.compile(r"(?i)\b(help(?:ed|ing|s)?|assist(?:ed|ing|s)?|support(?:ed|ing)|contribut(?:ed|ing)|participat(?:ed|ing)|took part)(?!\w)")      # a part in work that others did
SHARED = re.compile(r"(?i)\b(helped|helps|assisted|assists|supported|supports|contributed|participated|took part|(?:helping|assisting) with|I (?:help|assist|support))(?!\w)")      # says so itself. "I would love to help" does not
TIMES = set("time times hour hours day days daily week weeks weekly month months monthly year years yearly quarter".split())
EACH = re.compile(r"(?i)\b(?:an?|per|each|every) (hour|day|week|month|quarter|year)\b(?! ago)|\b(hourly|daily|weekly|monthly|quarterly|yearly|annually)\b")
DAYS = set("monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december".split())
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
    text = " ".join(w if w.strip(".,;:!?").casefold() not in DAYS else w.casefold() for w in text.split(" "))
    for m in WORD.finditer(text):
        w = m.group(); before = text[:m.start()].rstrip(" \t\"'“‘(*-–•")
        first = not before or before[-1] in ".!?:\n"
        odd = bool(re.search(r"[A-Z].*[A-Z]|[a-z][A-Z]|[+#]|[A-Za-z]\d|\d[A-Za-z]",w))
        if odd or w[0].isupper() and not first: found.append(w)
    return [w for w in found if w not in ("I","I'm","I've","I'd","I'll")]
def unit(m): w = (m[1] or m[2]).lower(); return dict(daily="day",annually="year").get(w,w.removesuffix("ly"))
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
    given = {unit(m) for m in EACH.finditer(source)}
    for m in EACH.finditer(text):
        if unit(m) not in given: out.append(("more",m[0]))
    # "Helped with watering" does not become "watered". Only a line that the sentence takes something from counts.
    lines = source.split("\n"); quiet = PLAIN|TIMES; of = lambda text:{stem(w) for w in words(text) if fold(w) not in quiet and not w[0].isdigit()}
    done = {s for line in lines if not SOFT.search(line) for s in of(line)}; soft = [(m[0],of(SOFT.sub("",line))-{stem(w) for w in names(line)}-done) for line in lines if (m := SOFT.search(line))]
    for clause in re.split(r"[.!?;\n]|,? and (?=I\b)",text):
        if not SHARED.search(clause): out += [("soft",w) for w,what in soft if of(clause)&what]
    seen,once = set(),[]
    for kind,w in out:
        if (f := fold(w)) not in seen: seen.add(f); once.append((kind,w))
    return once

# What the owner alone answers. It is never sent, and only an answer saved for the very same question fills it in.
SENSITIVE = re.compile(r"""(?ix)\b(?:salar\w*|compensation|wages?|remunerat\w*|income|earn\w*|paid(?!\ (?:search|media|social|ads?)\b)|total\ comp|pay(?!\ attention)|payrate|rate\ of\ pay|(?:desired|expected|current|minimum|target|hourly)\ (?:\w+\ )?rate|how\ much\ (?:\w+\ ){0,6}(?:make|want|expect|charge|ask|cost)\w*
    |sponsor\w*|visas?|citizen\w*|immigra\w*|permanent\ resident|green\ card|u\.?s\.?\ persons?|h-?1-?b|opt|cpt|ead|tn\ status|work\ (?:permit|status|eligib\w*)|(?:authori[sz]\w*|eligib\w*|allowed|permitted|entitled|right\ to|clearance)\ (?:\w+\ ){0,2}(?:work\w*|employ\w*)|(?:work|employment)\ (?:authori[sz]\w*|eligib\w*)|legally|work\ in\ the\ (?:u\.?s|united\ states)|unions?|i-?9
    |disab\w*|accommodat\w*|(?:your|physical|mental)\ (?:health|medical)|health\ (?:condition|issue|problem|status|insurance|history)\w*|medical\ (?:condition|exam\w*|histor\w*|leave|record|issue|test)\w*|physical\w*\ (?:\w+\ )?limit\w*|limitations?|pregnan\w*|impairment\w*|handicap\w*|illness\w*
    |veterans?|vets?|military|armed\ forces|army|navy|marines?|air\ force|coast\ guard|national\ guard|reserv(?:e|es|ist)|(?:served|serve)\ in\ (?:the|any)
    |rac(?:es?|ial)|ethnic\w*|hispanic|latin\w+|black\ or|african\ american|asian|caucasian|white\ or|pacific\ islander|native\ american|gender\w*|sex\w*|transgender|lgbt\w*|orientation|pronouns?|religio\w*|marital|married|spouse|children|origin|nationalit\w*|country|countries|age|birth\w*|dob|born|how\ old|(?:over|under|least)\ (?:18|21)|(?:18|21)\ (?:years|or\ older)
    |crim\w*|convict\w*|felon\w*|misdemeano\w*|arrest\w*|offen[cs]es?|pled|plead\w*|guilty|charged\ with|probation|background\ (?:check|screen|investigat)\w*|drug\w*|credit\ (?:check|history|score)|social\ security|ssn|passport|driver'?s?\ licen[sc]e
    |fired|terminated|dismissed|laid\ off|non-?compete\w*|restrictive|restrictions?)(?!\w)""")
# What gives such a thing away in an answer. Here ordinary words count for less, or honest answers could not be used.
TOLD = re.compile(r"(?i)\b(?:salar\w*|wages?|sponsor\w*|visas?|citizen\w*|green card|permanent resident|h-?1-?b|work authori[sz]ation|disab\w*|veterans?|pregnan\w*|felon\w*|convict\w*|misdemeano\w*|hispanic|latin[oax]|transgender|social security|ssn)(?!\w)")
MONEY = re.compile(r"[$€£]\s?\d|\b\d[\d,.]*\s?k?\s?(?:dollars|usd|an hour|per hour|/\s?h)",re.I)
def sensitive(question): return bool(SENSITIVE.search(fold(question)))
def kept(question,answer):
    """Whether a saved answer stays with the owner: the question or the answer itself is about such a thing."""
    return sensitive(question) or bool(TOLD.search(answer)) or bool(MONEY.search(answer))
def alike(question): return " ".join(re.sub(r"[\W_]+"," ",fold(question)).split())
