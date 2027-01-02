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
# Work by model (LOC-02): how soon a replaced line counts as rework, and how many periods are kept, newest first.
SOON = 7*86400
KEPT = dict(week=60, month=24)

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
    # Names with accents come as they are, so that they can be handed back to Git.
    return subprocess.check_output([*GIT, '-c', 'core.quotepath=false', *args], stdin=subprocess.DEVNULL, timeout=120,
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


def writers(sha, base, patches, brought, touched):
    """Who wrote the lines a merge added (LOC-02): for a file, one name, or a name for each line. Only a file that
    more than one model worked on, or one that was moved, is looked up line by line with Git's blame."""
    who, moved = {}, {path for path, patch in patches if patch.startswith('rename from ')}
    for path in {p for p, patch in patches if re.search(r'^\+', patch, re.M) and not patch.startswith('rename from ')}:
        names = touched.get(path, set())
        if len(names) == 1 and path not in moved:
            who[path] = next(iter(names))
        else:
            try:
                said = git('blame', '--porcelain', sha, '^'+base, '--', path)
            except subprocess.CalledProcessError:
                continue      # a name Git writes another way: its lines stay with the last commit, and the count goes on
            found = re.findall(r'^([0-9a-f]{40,64}) \d+ (\d+)', said, re.M)
            who[path] = {int(line): brought[commit][1] for commit, line in found if commit in brought}
    return who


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
    for row in git('log', '--reverse', '--first-parent', '--format=%x00%H %P%x01%ct%x01%s%x01%b', span).split('\x00')[1:]:
        ids, when, title, about = row.split('\x01', 3)
        sha, *parents = ids.split()
        tip = parents[1] if len(parents) > 1 else sha
        # The commits this merge brought in, each with who signed it and whether it is a merge itself.
        brought, touched = {}, defaultdict(set)
        if len(parents) > 1:
            # With each commit the files it changed. A merge lists only those it had to change itself.
            for each in git('log', '--no-renames', '--name-only', '--diff-merges=dense-combined',
                            '--format=%x00%H%x01%P%x01%B%x01', parents[0]+'..'+tip).split('\x00')[1:]:
                commit, above, message, paths = each.split('\x01', 3)
                brought[commit] = len(above.split()) > 1, credit(message)
                for path in filter(None, paths.split('\n')):
                    touched[path].add(brought[commit][1])
        model = brought[tip][1] if tip in brought else credit(git('show', '-s', '--format=%B', tip))
        # A merge of main into the branch is not a piece of work, unless there is nothing else.
        signers = sorted({name for merge, name in brought.values() if not merge} or {model})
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
        # A merge's body begins with the title of its pull request, which says more than the subject.
        said = (about.strip().split('\n')[0] if pr else '') or title
        said = ''.join(x if x.isprintable() else ' ' for x in said).strip()[:100]
        # A merge that only one model worked on needs nothing looked up.
        mixed = len({name for _, name in brought.values()} | {model}) > 1
        who = writers(sha, parents[0], patches, brought, touched) if mixed else {}
        yield pr[1] if pr else sha, model, sha, patches, int(when), docs[sha], said, signers, who


def thin(trend, join=lambda old, new: new):
    """At most POINTS points, evenly over time, each the last total of its stretch. The first and last stay."""
    if len(trend) <= POINTS:
        return trend
    first, last = trend[0][0], trend[-1][0]
    step = max(1, (last-first) / (POINTS-2))
    kept = {}
    for row in trend[1:]:
        at = int((row[0]-first) / step)
        kept[at] = join(kept[at], row) if at in kept else row
    return [trend[0], *kept.values()]


def together(old, new):
    """Two points in one stretch: the later figures, with the bigger merge's name and how many merges there were."""
    a, b = old[3], new[3]
    most = a if a[3] > b[3] else b
    return [*new[:3], [most[0], most[1], a[2]+b[2], most[3]]]


def period(when, kind):
    """The first day, UTC, of the week from Monday or the month that holds a time."""
    day = time.gmtime(when)
    if kind == 'month':
        return time.strftime('%Y-%m-01', day)
    return time.strftime('%Y-%m-%d', time.gmtime(when - day.tm_wday*86400))


def work(merged, files, replaced):
    """For each week and month: the pull requests, and for each model those it worked on, the app lines it added,
    how many main still holds, the test lines it still holds, and the app lines replaced soon (LOC-02)."""
    added, still, tests = Counter(), Counter(), Counter()
    for path, lines in files.items():
        test = area(path) == 'Tests'
        for model, batch in lines:
            if batch is not None:
                (tests if test else still)[batch, model] += 1
    for batch in merged:
        added.update(batch['added'])
    out = {}
    for kind, most in KEPT.items():
        found = {}
        for at, batch in enumerate(merged):
            total = found.setdefault(period(batch['when'], kind), [0, defaultdict(lambda: [0]*5)])
            total[0] += batch['pr']
            for model in batch['signers'] if batch['pr'] else ():
                total[1][model][0] += 1
            for column, counts in enumerate((added, still, tests, replaced), 1):
                for key in ((at, model) for model in batch['models']):
                    if counts[key]:
                        total[1][key[1]][column] += counts[key]
        out[kind] = [[start, prs, [[model, *each] for model, each in sorted(models.items())]]
                     for start, (prs, models) in sorted(found.items())[-most:]]
    return out


def report(rows, seed=None):
    # Each line is who wrote it and the merge that brought it, which the history kept from before does not say.
    files = defaultdict(list)
    merged, replaced = [], Counter()
    added, removed, trend, sha, when = Counter(), Counter(), [], '', 0
    split, docs = [], 0      # the areas at each point of the trend, and the lines of documentation so far
    if seed:
        files.update({path: [(g, None) for g, n in runs for _ in range(n)] for path, runs in seed['files'].items()})
        added.update(seed['added'])
        removed.update(seed['removed'])
        trend, sha, when = [list(x) for x in seed['trend']], seed['commit'], seed['trend'][-1][0]
        if 'split' in seed:
            split = [dict(zip(seed['areas'], x)) for x in seed['split']]
            docs = split[-1].get('Documentation', 0)
    # A kept history without its areas cannot say how much documentation there was, so the chart then stands alone.
    sorted_by_area = not seed or 'split' in seed
    # Each model's lines and the merge at each point. The history kept from before has neither.
    held = Counter(g for lines in files.values() for g, _ in lines)
    byModel, merges = [{} for _ in trend], [[0, '', 0, 0] for _ in trend]
    for pr, model, sha, patches, when, *more in rows:
        # Pull requests 1 and 2 of the first history were imports. The seed already counts them.
        group = 'Initial imports' if not seed and pr in ('#1', '#2') else model
        before = sum(held.values())
        number = int(pr[1:]) if pr.startswith('#') else 0
        signers, who = more[2:4] if len(more) > 3 else ([model], {})
        # The imports are not work that anyone's model did.
        batch = None if group == 'Initial imports' else len(merged)
        if batch is not None:
            merged.append(dict(when=when, pr=pr.startswith('#'), signers=signers, models=set(signers) | {model}, added=Counter()))
        # Every move first, so two files that swap names do not mix.
        moves = {path: patch[12:] for path, patch in patches if patch.startswith('rename from ')}
        files.update({new: lines for new, lines in [(new, files.pop(old, [])) for new, old in moves.items()]})
        for path, patch in patches:
            if patch.startswith('rename from '):
                continue
            lines = files[path]
            own, test = who.get(path, {}), area(path) == 'Tests'
            for line in patch.split('\n'):
                if line.startswith('@@'):
                    start, size = re.search(r'\+(\d+)(?:,(\d+))?', line).groups()
                    pos = int(start) - int(size != '0')
                elif line.startswith('+'):
                    name = group if batch is None else own if isinstance(own, str) else own.get(pos+1, group)
                    lines.insert(pos, (name, batch))
                    pos += 1
                    added[name] += 1
                    held[name] += 1
                    if batch is not None:
                        merged[batch]['models'].add(name)
                        if not test:
                            merged[batch]['added'][batch, name] += 1
                elif line.startswith('-'):
                    name, since = lines.pop(pos)
                    held[name] -= 1
                    removed[group] += 1
                    # A line taken out or edited soon after it was merged, by a later merge.
                    if since is not None and since != batch and not test and when - merged[since]['when'] <= SOON:
                        replaced[since, name] += 1
                elif line.startswith(' '):
                    pos += 1
        total = sum(map(len, files.values()))
        trend.append([when, total])
        byModel.append(+held)
        merges.append([number, more[1] if len(more) > 1 else '', 1, abs(total-before)])
        if sorted_by_area:
            docs += more[0] if more else 0
            now = Counter({'Documentation': docs})
            for path, lines in files.items():
                now[area(path)] += len(lines)
            split.append(now)
    remaining = Counter(g for lines in files.values() for g, _ in lines)
    joined = dict(joined=seed['trend'][-1][0]) if seed else {}
    # Each day's last total, taken before thinning, which may drop it.
    days = {time.strftime('%Y-%m-%d', time.gmtime(t)): total for t, total in trend}
    # Thinned with the trend, so that each point keeps its own areas.
    points = thin([[*point, parts, merge, models] for point, parts, merge, models in
                   zip(trend, split if sorted_by_area else [None]*len(trend), merges, byModel)],
                  lambda old, new: [*together([*old[:3], old[3]], [*new[:3], new[3]]), new[4]])
    names = [name for name in NAMES if sorted_by_area and any(point[2].get(name) for point in points)]
    where = dict(areas=names, split=[[point[2].get(name, 0) for name in names] for point in points]) if sorted_by_area else {}
    models = sorted({g for point in points for g in point[4]}, key=lambda g: (-remaining[g], g))
    where.update(models=models, held=[[point[4].get(g, 0) for g in models] if point[4] else [] for point in points],
                 merges=[point[3][:3] for point in points], work=work(merged, files, replaced))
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
