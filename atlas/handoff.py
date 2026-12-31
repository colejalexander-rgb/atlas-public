"""Stage a manually downloaded note for review. Never execute or merge it."""
import sys, re
from pathlib import Path
import app   # names every table, which the database needs before it opens
import screen
from storage import db

def parse(text,new=True):
    """`new` is False for a note already in the inbox, which must stay readable."""
    if len(text)>8192:
        raise ValueError('Invalid revision or note size')
    fields={}
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        name,sep,value=line.partition(':')
        if not sep or not value.strip() or name in fields:
            raise ValueError('Use one named field per line')
        fields[name]=value.strip()
    if new and screen.secret(text):
        raise ValueError(screen.MESSAGE)
    if set(fields)!={'Project','Base','ID','Evidence','Next'} or fields['Project'] not in ('ATLAS','RELAY'):
        raise ValueError('Incorrect project or fields')
    key=fields['ID']
    if not re.fullmatch('[A-Za-z0-9_-]{1,64}',key) or not re.fullmatch('[1-9][0-9]{0,8}',fields['Base']):
        raise ValueError('Invalid ID or revision')
    return key,int(fields['Base']),'\n'.join(f"{k}: {fields[k]}" for k in sorted(fields))

def ready(c,current):
    """Open the inbox. A note's stored state is review, conflict or merged."""
    if current<1:
        raise ValueError("Invalid brief revision")
    c.execute('CREATE TABLE IF NOT EXISTS inbox(id TEXT, note TEXT, status TEXT, base INTEGER, UNIQUE(id,note))')
    if 'base' not in {row[1] for row in c.execute('PRAGMA table_info(inbox)')}:
        c.execute('ALTER TABLE inbox ADD COLUMN base INTEGER')
        for key,note in c.execute('SELECT id,note FROM inbox').fetchall():
            _,base,_=parse(note,False)
            c.execute('UPDATE inbox SET base=? WHERE id=? AND note=?',(base,key,note))
    # Earlier versions stored a stale note as a conflict. A true conflict has two texts for one ID.
    c.execute("UPDATE inbox SET status='review' WHERE status='conflict' AND id IN (SELECT id FROM inbox GROUP BY id HAVING count(*)=1)")

def seen(status,base,current):
    # Stale depends on the revision being asked about, so it is worked out here and never stored.
    return 'stale' if status=='review' and base!=current else status

def inbox(current):
    with db() as c:
        ready(c,current)
        return [(key,base,seen(status,base,current),note) for key,base,status,note in
                c.execute("SELECT id,base,status,note FROM inbox ORDER BY id,note")]

def stage(text,current):
    key,base,canonical=parse(text)
    with db() as c:
        ready(c,current)
        prior=c.execute("SELECT note,status FROM inbox WHERE id=?",(key,)).fetchall()
        for old,status in prior:
            if parse(old,False)[2]==canonical:
                return 'conflict' if status=='conflict' else 'duplicate' if status=='merged' or base==current else 'stale'
        status='conflict' if prior else 'review'
        c.execute("UPDATE inbox SET status='conflict' WHERE id=? AND status='review'",(key,))
        c.execute('INSERT INTO inbox(id,note,status,base) VALUES(?,?,?,?)',(key,canonical,status,base))
        return seen(status,base,current)

def merged(key,current):
    """Record that the reviewer has added this note to the brief at the given revision."""
    with db() as c:
        ready(c,current)
        rows=c.execute("SELECT base,status FROM inbox WHERE id=?",(key,)).fetchall()
        states={seen(status,base,current) for base,status in rows}
        if not rows:
            raise ValueError(f"No staged note with ID {key}")
        if states!={'review'}:
            raise ValueError(f"Note {key} is {', '.join(sorted(states))}, not waiting for review at revision {current}")
        c.execute("UPDATE inbox SET status='merged' WHERE id=?",(key,))
        return 'merged'

if __name__=='__main__':
    usage='Use: handoff.py [stage] NOTE.md REVISION | list REVISION | merged ID REVISION'
    args=sys.argv[1:]
    command=args.pop(0) if args and args[0] in ('stage','list','merged') else 'stage'
    if len(args)!=(1 if command=='list' else 2) or not args[-1].isdigit():
        sys.exit(usage)
    try:
        if command=='list':
            for key,base,status,_ in inbox(int(args[0])):
                print(f'{key}  base {base}  {status}')
        elif command=='merged':
            print(merged(args[0],int(args[1])))
        else:
            print(stage(Path(args[0]).read_text(encoding='utf-8-sig'),int(args[1])))
    except (ValueError,OSError) as error:
        sys.exit(str(error))
