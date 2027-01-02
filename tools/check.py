"""Local preflight. Humans verify linked evidence and authenticated identities."""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import rules
from rules import identity, mapping

ROOT = Path(__file__).resolve().parent.parent
# A new spec goes beside the others of its kind, not at the end. Then two branches can each add one.
SPECS = {
    'docs/ai/specs/POOL-01.md': ('ebaecbf3a576', 'POOL-01 v1', {'W1','W2','W3','W4','W5','W6','G1','G2','G3','G4','D1','D2','D3'}),
    'docs/ai/SPEC.md#p0-v1--28-december-2026': ('ebaecbf3a576', 'P0 v1', {'FLOW-1','TRACE-1','MEM-1'}),
    'docs/ai/SPEC.md#job-01-v1': ('ebaecbf3a576', 'JOB-01 v1', {'JOB-01a','JOB-01b','JOB-01c'}),
    'docs/ai/specs/JOB-02.md': ('ebaecbf3a576', 'JOB-02 v1', {'JOB-1','JOB-2','JOB-3','JOB-4','JOB-5'}),
    'docs/ai/specs/GIG-01.md': ('ebaecbf3a576', 'GIG-01 v1', {'GIG-1','GIG-2','GIG-3'}),
    'docs/ai/specs/NET-02.md': ('8e5d468a4785', 'NET-02 v2', {'NEXT-1','NEXT-2','NEXT-3','NEXT-4','NEXT-5','NEXT-6','NEXT-7'}),
    'docs/ai/specs/MON-02.md': ('4875a4914cfd', 'MON-02 v1', {'HEALTH-1','HEALTH-2','HEALTH-3','HEALTH-4','HEALTH-5','HEALTH-6'}),
    'docs/ai/specs/SERV-03.md': ('ebaecbf3a576', 'SERV-03 v1', {'SREAD-1','SREAD-2','SREAD-3','SREAD-4'}),
    'docs/ai/specs/SERV-06.md': ('a4d03cbca83a', 'SERV-06 v2', {'FLOW-1','FLOW-2','FLOW-3','FLOW-4','FLOW-5'}),
    'docs/ai/specs/SERV-04.md': ('ebaecbf3a576', 'SERV-04 v2', {'USE-1','USE-2','USE-3'}),
    'docs/ai/specs/LOC-02.md': ('32bbd2e3224a', 'LOC-02 v1', {'WORK-1','WORK-2','WORK-3','WORK-4','WORK-5'}),
    'docs/ai/specs/FUEL-01.md': ('ebaecbf3a576', 'FUEL-01 v3', {'FUEL-1','FUEL-2','FUEL-3','FUEL-4','FUEL-5','FUEL-6','FUEL-7'}),
    'docs/ai/specs/CREW-01.md': ('ebaecbf3a576', 'CREW-01 v2', {'CREW-1','CREW-2','CREW-3','CREW-4','CREW-5','CREW-6'}),
    'docs/ai/specs/MAP-01.md': ('ebaecbf3a576', 'MAP-01 v1', {'MAP-1','MAP-2','MAP-3','MAP-4','MAP-5'}),
    'docs/ai/specs/MAP-02.md': ('ebaecbf3a576', 'MAP-02 v1', {'MAP-6','MAP-7','MAP-8','MAP-9','MAP-10'}),
    'docs/ai/specs/MAP-03.md': ('ebaecbf3a576', 'MAP-03 v1', {'MAP-11','MAP-12'}),
    'docs/ai/specs/CREW-02.md': ('ebaecbf3a576', 'CREW-02 v1', {'CREW-7','CREW-8','CREW-9'}),
    'docs/ai/specs/CHECK-01.md': ('ebaecbf3a576', 'CHECK-01 v1', {'CHECK-1','CHECK-2','CHECK-3','CHECK-4'}),
    'docs/ai/specs/FUEL-02.md': ('ebaecbf3a576', 'FUEL-02 v1', {'FUEL-10','FUEL-11','FUEL-12'}),
    'docs/ai/specs/FUEL-03.md': ('defeff22920c', 'FUEL-03 v1', {'FUEL-20','FUEL-21','FUEL-22','FUEL-23','FUEL-24'}),
    'docs/ai/specs/GIVE-01.md': ('ebaecbf3a576', 'GIVE-01 v1', {'GIVE-1','GIVE-2','GIVE-3'}),
    'docs/ai/specs/READ-01.md': ('ebaecbf3a576', 'READ-01 v1', {'READ-1','READ-2','READ-3'}),
    'docs/ai/specs/OWN-01.md': ('ebaecbf3a576', 'OWN-01 v1', {'OWN-1','OWN-2','OWN-3','OWN-4','OWN-5'}),
    'docs/ai/specs/OWN-02.md': ('ebaecbf3a576', 'OWN-02 v1', {'OWN-6','OWN-7','OWN-8'}),
    'docs/ai/specs/OWN-03.md': ('ebaecbf3a576', 'OWN-03 v1', {'OWN-9','OWN-10','OWN-11','OWN-12'}),
    'docs/ai/specs/OWN-04.md': ('ebaecbf3a576', 'OWN-04 v1', {'OWN-13','OWN-14','OWN-15'}),
    'docs/ai/specs/BOX-01.md': ('ebaecbf3a576', 'BOX-01 v1', {'BOX-1','BOX-2','BOX-3','BOX-4'}),
    'docs/ai/specs/BOX-02.md': ('3c3924c49244', 'BOX-02 v3', {'BOX-5','BOX-6','BOX-7','BOX-8','BOX-9','BOX-10','BOX-11'}),
    'docs/ai/specs/GATE-01.md': ('df5bd388be83', 'GATE-01 v3', {'GATE-1','GATE-2','GATE-3','GATE-4','GATE-5','GATE-6'}),
    'docs/ai/specs/GATE-02.md': ('73446b87a58c', 'GATE-02 v1', {'GATE-7','GATE-8','GATE-9'}),
    'docs/ai/specs/TEAM-02.md': ('9cc7b66996e3', 'TEAM-02 v1', {'SHOWN-1','SHOWN-2','SHOWN-3','SHOWN-4','SHOWN-5'}),
    'docs/ai/specs/ADVISE-01.md': ('5b8eb59acc9d', 'ADVISE-01 v1', {'ADV-1','ADV-2','ADV-3','ADV-4','ADV-5','ADV-6','ADV-7','ADV-8'}),
    'docs/ai/specs/PROOF-01.md': ('bfe986671719', 'PROOF-01 v2', {'PROOF-1','PROOF-2','PROOF-3','PROOF-4'}),
    'docs/ai/specs/OWNER-01.md': ('e45b2a793cbd', 'OWNER-01 v1', {'POWN-1','POWN-2','POWN-3','POWN-4','POWN-5','POWN-6','POWN-7','POWN-8','POWN-9','POWN-10'}),
    'docs/ai/specs/NOTES-02.md': ('afcc827e850c', 'NOTES-02 v1', {'AREA-1','AREA-2','AREA-3','AREA-4','AREA-5'}),
    'docs/ai/specs/LINE-02.md': ('6ec9666b28a5', 'LINE-02 v1', {'DESIGN-1','DESIGN-2','DESIGN-3','DESIGN-4','DESIGN-5'}),
    'docs/ai/specs/LINE-03.md': ('294d78b14f02', 'LINE-03 v1', {'FIRST-1','FIRST-2','FIRST-3','FIRST-4','FIRST-5','FIRST-6'}),
    'docs/ai/specs/LINE-04.md': ('b891ad03c4c7', 'LINE-04 v1', {'PULL-1','PULL-2','PULL-3','PULL-4','PULL-5','PULL-6','PULL-7'}),
    'docs/ai/specs/QUEUE-01.md': ('33e8d2a53856', 'QUEUE-01 v1', {'QUEUE-1','QUEUE-2','QUEUE-3','QUEUE-4'}),
    'docs/ai/specs/STICK-01.md': ('fe43336a92b3', 'STICK-01 v1', {'STICK-1','STICK-2','STICK-3','STICK-4','STICK-5','STICK-6'}),
    'docs/ai/specs/TICK-01.md': ('90b495904cfa', 'TICK-01 v2', {'TICK-1','TICK-2','TICK-3','TICK-4','TICK-5','TICK-6','TICK-7'}),
    'docs/ai/specs/GATE-03.md': ('7538ee3b22cd', 'GATE-03 v2', {'GATE-10','GATE-11','GATE-12','GATE-13'}),
    'docs/ai/specs/CHAT-01.md': ('ebaecbf3a576', 'CHAT-01 v1', {'CHAT-1','CHAT-2','CHAT-3','CHAT-4','CHAT-5','CHAT-6','CHAT-7'}),
    'docs/ai/specs/CHAT-02.md': ('ebaecbf3a576', 'CHAT-02 v1', {'CHAT-8','CHAT-9','CHAT-10','CHAT-11'}),
    'docs/ai/specs/DEV-01.md': ('be231c65a972', 'DEV-01 v2', {'DEV-1','DEV-2','DEV-3','DEV-4','DEV-5','DEV-6','DEV-7','DEV-8','DEV-9'}),
    'docs/ai/specs/FIN-19.md': ('8d68db1457d2', 'FIN-19 v1', {'WHATIF-1','WHATIF-2','WHATIF-3','WHATIF-4','WHATIF-5','WHATIF-6','WHATIF-7'}),
    'docs/ai/specs/INCOME-05.md': ('970b98937c4a', 'INCOME-05 v1', {'AUCTION-1','AUCTION-2','AUCTION-3','AUCTION-4','AUCTION-5','AUCTION-6','AUCTION-7'}),
    'docs/ai/specs/INCOME-08.md': ('15e9ca4322a9', 'INCOME-08 v1', {'COMPARE-1','COMPARE-2','COMPARE-3','COMPARE-4','COMPARE-5','COMPARE-6','COMPARE-7'}),
    'docs/ai/specs/JOB-28.md': ('28ddb36e10d1', 'JOB-28 v1', {'SERVICE-1','SERVICE-2','SERVICE-3','SERVICE-4','SERVICE-5','SERVICE-6','SERVICE-7'}),
    'docs/ai/specs/JOB-24.md': ('580521aaab79', 'JOB-24 v2', {'DRAFT-1','DRAFT-2','DRAFT-3','DRAFT-4','DRAFT-5','DRAFT-6','DRAFT-7','DRAFT-8','DRAFT-9','DRAFT-10','DRAFT-11'}),
    'docs/ai/specs/JOB-25.md': ('efeab71ec9df', 'JOB-25 v1', {'CAREER-1','CAREER-2','CAREER-3','CAREER-4','CAREER-5','CAREER-6','CAREER-7','CAREER-8'}),
    'docs/ai/specs/SPEED-03.md': ('b22721308f4b', 'SPEED-03 v1', {'YEARS-1','YEARS-2','YEARS-3','YEARS-4','YEARS-5'}),
    'docs/ai/specs/JOB-33.md': ('ede112eba42e', 'JOB-33 v1', {'ROLE-1','ROLE-2','ROLE-3','ROLE-4','ROLE-5','ROLE-6','ROLE-7','ROLE-8'}),
}


def canonical(commit, repo=ROOT):
    """The full ID of a commit written in short or full form, or None when it does not name exactly one commit."""
    short = identity(commit)
    if not re.fullmatch('[a-f0-9]{12,64}',short):
        return None
    try:
        done = subprocess.run(['git','rev-parse','--verify','--quiet',short+'^{commit}'],
                              cwd=repo,capture_output=True,text=True)
    except OSError:
        return None
    full = done.stdout.strip()
    # A branch or tag can be named like a commit ID, so the answer must start with what was asked.
    return full if done.returncode == 0 and full.startswith(short) else None


def in_history(commit, head, repo=ROOT):
    """True when commit is an earlier commit than head and an ancestor of it in this checkout."""
    commit, head = canonical(commit,repo), canonical(head,repo)
    if not commit or not head or commit == head:
        return False
    return subprocess.run(['git','merge-base','--is-ancestor',commit,head],cwd=repo,capture_output=True).returncode == 0


def section(text, heading):
    """One spec, from its heading to the next one."""
    found = re.search(r'(?ms)^## '+re.escape(str(heading))+r'(?: [^\n]*)?\n(.*?)(?=^## |\Z)',text)
    return found[1].strip() if found else ''


def frozen(spec, repo=ROOT):
    """True when the spec reads the same now as in its baseline commit. Older specs landed with their code, so only
    specs in docs/ai/specs, which are committed alone first, can be compared."""
    base, heading, _ = SPECS.get(str(spec), (None,None,None))
    if not base or not spec.startswith('docs/ai/specs/'):
        return bool(base)
    try:
        # Until 31 December 2026 the specs lay in process/specs.
        for at in (spec,spec.replace('docs/ai/','process/')):
            done = subprocess.run(['git','show',f'{base}:{at}'],cwd=repo,capture_output=True)
            if done.returncode == 0:
                break
        then, today = done.stdout.decode('utf8'), (Path(repo)/spec).read_text(encoding='utf8')
    except (OSError, ValueError):
        return False
    agreed = section(then.replace('\r\n','\n'),heading)
    # A linked file may move to another folder. Its name and all other text may not change.
    bare = lambda text: re.sub(r'\]\((?:\.\./)+(?:[\w-]+/)*',r'](',text)
    return done.returncode == 0 and bool(agreed) and bare(agreed) == bare(section(today,heading))


def evidence(s):
    """What Atlas accepts, and a file must also be in this checkout."""
    if not rules.reference(s):
        return False
    if s.casefold().startswith('https://'):
        return True
    try:
        path = (ROOT/s).resolve()
        return path.is_relative_to(ROOT) and path.is_file()
    except (OSError, ValueError):
        return False


def blockers(record, head, release=False):
    """The shared rules, with the agreed spec looked up in this checkout."""
    name = str(mapping(record).get('spec'))
    base, heading, ids = SPECS.get(name, (None,None,set()))
    spec = ROOT/name.split('#')[0] if ids else ROOT/'missing'
    body = section(spec.read_text(encoding='utf8'),heading) if spec.is_file() else ''
    listed = set(re.findall(r'(?m)^\d+\. ([\w-]+)\. ',body))
    return rules.blockers(record,head,ids,base,listed == ids,evidence,release)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('record', type=Path)
    parser.add_argument('head')
    parser.add_argument('--release', action='store_true')
    args = parser.parse_args()
    try:
        record = json.loads(args.record.read_text(encoding='utf8'))
    except (OSError, ValueError) as error:
        print('Blocked by unreadable record:', error)
        sys.exit(1)
    missing = blockers(record, args.head, args.release)
    if not frozen(mapping(record).get('spec')):
        missing.append('spec differs from its baseline commit')
    if args.release and not in_history(mapping(mapping(record).get('deployment')).get('prior_commit'), args.head):
        missing.append('prior release is not an earlier commit in this history')
    print('Blocked by ' + ', '.join(missing) if missing else 'Record complete for manual verification')
    sys.exit(bool(missing))
