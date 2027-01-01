"""Count Atlas's lines of code over time from a full checkout (LOC-01). No network or Git writes.

atlas/Dockerfile runs this at every build, so each update of Atlas recounts itself.
    python tools/loc.py [REF [TARGET]]
"""
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path


# The reader on the desktop points this at its own bare copy.
GIT = ['git']
KINDS = '.py', '.js', '.mjs', '.cjs', '.sh', '.html', '.css', '.ps1'
# The history before the public copy began: the line counts as they stood at its import commit.
SEED = Path(__file__).with_name('loc-seed.json')
POINTS = 200

# Where the lines go (LOC-01 v4). A file is placed by its path alone. The first rule that fits wins, so a test is a test
# whatever it tests, and a Markdown file is documentation wherever it lies. A new file in atlas/ counts as Atlas core
# unless its name puts it with an app. A new folder is Not sorted yet, and tools/test_loc.py asks for a line here.
PART = r'atlas/page/(script|style)/\d+-'     # the page's own parts, named by area
AREAS = tuple((name, re.compile(rule)) for name, rule in (
    ('Tests', r'(.*/)?((test|smoke)([_.-][^/]*)?\.[^/.]+|[^/]*[_-](test|fixture)\.[^/.]+|fixture\.js|(api|browser)_case\.py|render\.cjs|analysis_check\.cjs)$'),
    ('Documentation', r'.*\.md$'),
    ('Job Search', r'(apps/)?jobs/|atlas/(job_|word_search|adapters/jobsearch/)|'+PART+'job'),
    ('Finance', r'(apps/)?finance/|atlas/(bank|ledger|history\.js)|'+PART+'(finance|pace|loans|subscriptions|bank)'),
    ('Food', r'atlas/food|'+PART+'food'),
    ('Income experiments', r'(apps/)?experiments/|atlas/(income|auctions|resale)|'+PART+'(income|resale)'),
    ('Burble', r'(apps/)?burble/|atlas/burble|'+PART+'burble'),
    ('GigCheck', r'(apps/)?gigcheck/|atlas/gig|'+PART+'(gigcheck|forecast)'),
    ('Atlas core', r'atlas/'),
    ('Tools and setup', r'(\.github|apps|tools|bridge|design|docs|home|host-readiness|install|linux|media|migration|monitoring|network|parked|process|sdr|template)/|verify\.py$')))
UNSORTED = 'Not sorted yet'
NAMES = [name for name, _ in AREAS]+[UNSORTED]
# The joined guide repeats its chapters, so it would count them twice.
DOCS = '*.md', ':(exclude)Human Read-Me/Complete-Guide.md'


@lru_cache(maxsize=None)
def area(path):
    return next((name for name, rule in AREAS if rule.match(path)), UNSORTED)


def git(*args):
    # No window flashes up when a scheduled task on Windows runs this.
    return subprocess.check_output([*GIT, *args], stdin=subprocess.DEVNULL, timeout=120,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).decode(errors='replace')


def credit(message):
    for pattern in (r'AI-Model: (.+)', r'Co-Authored-By: ((?:Claude|GPT|Codex|Gemini)[^<\n]+) <.*>', r'AI-Provider: (.+)'):
        names = {x.strip() for x in re.findall('^'+pattern+'$', message, re.M | re.I)}
        if names:
            name = next(iter(names))
            if len(names) == 1 and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ./_-]{0,47}', name):
                # One model, one row: claude-opus-5-6 is Claude Opus 5.6.
                raw = re.fullmatch(r'claude-(opus|sonnet|haiku|fable)-(\d+)(?:-(\d+))?', name)
                return f'Claude {raw[1].title()} {".".join(filter(None, raw.groups()[1:]))}' if raw else name
            return 'Unknown'
    return 'Unknown'


def history(ref, after=None):
    """Each merge to main after the given commit, oldest first, with when it was made."""
    if git('rev-parse', '--is-shallow-repository').strip() != 'false':
        raise ValueError('Full Git history required')
    span = after+'..'+ref if after else ref
    # How many lines of documentation each merge added, all in one read.
    docs, at = Counter(), ''
    for line in git('log', '--first-parent', '--diff-merges=first-parent', '--no-renames', '--no-ext-diff', '--no-textconv',
                    '--numstat', '--format=%x01%H', span, '--', *DOCS).splitlines():
        if line.startswith('\x01'):
            at = line[1:]
        elif line:
            more, less, _ = line.split('\t', 2)
            docs[at] += int(more)-int(less) if more != '-' else 0
    for row in git('log', '--reverse', '--first-parent', '--format=%H %P|%ct|%s', span).splitlines():
        ids, when, title = row.split('|', 2)
        sha, *parents = ids.split()
        tip = parents[1] if len(parents) > 1 else sha
        model = credit(git('show', '-s', '--format=%B', tip))
        pr = re.match(r'Merge pull request (#\d+) ', title)
        # Only the files that count are compared, so a moved one keeps the credits it had.
        diff = git('diff-tree', '--root', '--no-commit-id', '-M', '--no-ext-diff', '--no-textconv',
                   '-p', '-r', *parents[:1], sha, '--', *('*'+x for x in KINDS), ':(exclude)Human Read-Me', ':(exclude)docs/human', ':(exclude)tools/combine.py')   # it lay with the guides, which were never counted
        patches = []
        for block in re.split(r'^diff --git ', diff, flags=re.M)[1:]:
            header, _, body = block.partition('\n')
            path = header[2:].rsplit(' b/', 1)[0]
            moved = re.search(r'^rename from (.+)\nrename to (.+)$', body.split('\n@@ ')[0], re.M)
            if moved:
                patches.append((moved[2], 'rename from '+moved[1]))
                path = moved[2]
            if '\n@@ ' in body:
                patches.append((path, body[body.index('\n@@ ')+1:]))
        yield pr[1] if pr else sha, model, sha, patches, int(when), docs[sha]


def thin(trend):
    """At most POINTS points, evenly over time, each the last total of its stretch. The first and last stay."""
    if len(trend) <= POINTS:
        return trend
    first, last = trend[0][0], trend[-1][0]
    step = max(1, (last-first) / (POINTS-2))
    kept = {int((row[0]-first) / step): row for row in trend[1:]}
    return [trend[0], *kept.values()]


def report(rows, seed=None):
    files = defaultdict(list)
    added, removed, trend, sha, when = Counter(), Counter(), [], '', 0
    split, docs = [], 0      # the areas at each point of the trend, and the lines of documentation so far
    if seed:
        files.update({path: [g for g, n in runs for _ in range(n)] for path, runs in seed['files'].items()})
        added.update(seed['added'])
        removed.update(seed['removed'])
        trend, sha, when = [list(x) for x in seed['trend']], seed['commit'], seed['trend'][-1][0]
        if 'split' in seed:
            split = [dict(zip(seed['areas'], x)) for x in seed['split']]
            docs = split[-1].get('Documentation', 0)
    # A kept history without its areas cannot say how much documentation there was, so the chart then stands alone.
    sorted_by_area = not seed or 'split' in seed
    for pr, model, sha, patches, when, *more in rows:
        # Pull requests 1 and 2 of the first history were imports. The seed already counts them.
        group = 'Initial imports' if not seed and pr in ('#1', '#2') else model
        # Every move first, so two files that swap names do not mix.
        moves = {path: patch[12:] for path, patch in patches if patch.startswith('rename from ')}
        files.update({new: lines for new, lines in [(new, files.pop(old, [])) for new, old in moves.items()]})
        for path, patch in patches:
            if patch.startswith('rename from '):
                continue
            lines = files[path]
            for line in patch.split('\n'):
                if line.startswith('@@'):
                    start, size = re.search(r'\+(\d+)(?:,(\d+))?', line).groups()
                    pos = int(start) - int(size != '0')
                elif line.startswith('+'):
                    lines.insert(pos, group)
                    pos += 1
                    added[group] += 1
                elif line.startswith('-'):
                    lines.pop(pos)
                    removed[group] += 1
                elif line.startswith(' '):
                    pos += 1
        trend.append([when, sum(map(len, files.values()))])
        if sorted_by_area:
            docs += more[0] if more else 0
            now = Counter({'Documentation': docs})
            for path, lines in files.items():
                now[area(path)] += len(lines)
            split.append(now)
    remaining = Counter(x for lines in files.values() for x in lines)
    joined = dict(joined=seed['trend'][-1][0]) if seed else {}
    # Each day's last total, taken before thinning, which may drop it.
    days = {time.strftime('%Y-%m-%d', time.gmtime(t)): total for t, total in trend}
    # Thinned with the trend, so that each point keeps its own areas.
    points = thin([[*point, parts] for point, parts in zip(trend, split if sorted_by_area else [None]*len(trend))])
    names = [name for name in NAMES if sorted_by_area and any(parts.get(name) for _, _, parts in points)]
    where = dict(areas=names, split=[[parts.get(name, 0) for name in names] for _, _, parts in points]) if sorted_by_area else {}
    return dict(revision=sha[:12], at=when, **joined, trend=[point[:2] for point in points], days=sorted(days.items()), **where, rows=[
        [g, added[g], removed[g], remaining[g]]
        for g in sorted(added.keys() | removed.keys(), key=lambda g: (-remaining[g], g))])


def count(ref='HEAD'):
    seed = json.loads(SEED.read_text(encoding='utf8')) if SEED.exists() else None
    # A checkout without the import commit, such as the private archive, is counted from its own start.
    if seed and seed['commit'] not in git('log', '--first-parent', '--format=%H', ref).split():
        seed = None
    return dict(report(history(ref, seed and seed['commit']), seed), read=int(time.time()))


if __name__ == '__main__':
    data = count(*sys.argv[1:2])
    target = Path(sys.argv[2]) if len(sys.argv)>2 else Path(__file__).resolve().parents[1] / 'atlas' / 'loc.json'
    target.write_text(json.dumps(data, separators=(',', ':'))+'\n', encoding='utf8')
    print('Counted', data['trend'][-1][1], 'lines at', data['revision'])
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf8') as out:
            print('### Estimated code credits at', data['revision'], file=out)
            print('Group | Added | Removed | Remaining\n---|---:|---:|---:', file=out)
            for row in data['rows']:
                print(' | '.join(map(str,row)), file=out)
