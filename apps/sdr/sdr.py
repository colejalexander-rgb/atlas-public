"""Receive-only decoding of public weather alert headers (NOAA SAME), from recorded audio. Stdlib only.

Roadmap R2 and R5 on labeled sample audio. Nothing transmits or decrypts, and no receiver is driven here.
SAME is 520.83 bits a second: a one is 2083.3 Hz, a zero 1562.5 Hz, eight bits a byte, lowest first.
Each header is sent three times, and the three are voted against each other.
"""
import argparse, json, math, re, struct, wave
from array import array
from collections import Counter
from itertools import combinations

BAUD,MARK,SPACE = 3125/6,6250/3,1562.5
PREAMBLE = b"\xab"*16
HEADER = re.compile(r"ZCZC-(EAS|CIV|WXR|PEP)-([A-Z]{3})((?:-[0-9]{6}){1,31})\+([0-9]{4})-([0-9]{7})-([A-Za-z0-9/ ]{1,8})-")

def parse(header):
    """The fields of one header, or a ValueError. Times are UTC: day of year, hour, minute."""
    m = HEADER.fullmatch(header)
    if not m: raise ValueError("not a SAME alert header")
    origin,event,areas,valid,issued,sender = m.groups()
    day,hour,minute = int(issued[:3]),int(issued[3:5]),int(issued[5:])
    if not (1<=day<=366 and hour<24 and minute<60 and int(valid[2:])<60): raise ValueError("impossible time in header")
    return dict(originator=origin,event=event,areas=areas[1:].split("-"),minutes=int(valid[:2])*60+int(valid[2:]),
                issued=issued,sender=sender.strip())

def bits(data): return [b>>i&1 for b in data for i in range(8)]

def encode(messages,rate=22050,gap=1.0):
    """Sample audio for tests: each message three times, as the broadcast does."""
    out,phase,t = [],0.0,0.0
    quiet = [0.0]*int(rate*gap)
    for message in messages:
        for _ in range(3):
            out += quiet
            t = 0.0
            for bit in bits(PREAMBLE+message.encode("ascii")):
                t += rate/BAUD
                while t>=1:
                    phase += 2*math.pi*(MARK if bit else SPACE)/rate
                    out.append(.6*math.sin(phase)); t -= 1
    return out+quiet

def write_wav(path,samples,rate=22050):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h",int(max(-1,min(1,s))*32767)) for s in samples))

def read_wav(path):
    with wave.open(str(path),"rb") as w:
        if w.getsampwidth()!=2 or w.getnchannels()!=1: raise ValueError("expects 16-bit mono audio")
        if w.getnframes()>w.getframerate()*180: raise ValueError("expects at most three minutes")
        frames = w.readframes(w.getnframes())
        return [x/32768 for x, in struct.iter_unpack("<h",frames)],w.getframerate()

def energies(samples,rate,freq):
    """Running sums, so the energy in any window costs two subtractions."""
    re_,im = array("d",[0.0]),array("d",[0.0])
    step = 2*math.pi*freq/rate
    for n,x in enumerate(samples):
        re_.append(re_[-1]+x*math.cos(step*n)); im.append(im[-1]+x*math.sin(step*n))
    return re_,im

def bursts(samples,rate):
    """Every message found, with where it started. Several clock phases are tried."""
    width = rate/BAUD
    (mr,mi),(sr,si) = energies(samples,rate,MARK),energies(samples,rate,SPACE)
    def one(a,b): return (mr[b]-mr[a])**2+(mi[b]-mi[a])**2 > (sr[b]-sr[a])**2+(si[b]-si[a])**2
    sync = "".join(map(str,bits(b"\xab\xab")))
    found = []
    for step in range(6):
        start = step*width/6
        count = int((len(samples)-start)/width)
        stream = "".join("1" if one(int(start+k*width),int(start+(k+1)*width)) else "0" for k in range(count))
        for head in ("ZCZC","NNNN"):
            want = sync+"".join(map(str,bits(head.encode())))
            at = stream.find(want)
            while at>=0:
                text,i = "",at+len(sync)
                while i+8<=len(stream) and len(text)<268:
                    ch = int(stream[i:i+8][::-1],2)
                    if not 32<=ch<127: break
                    text += chr(ch); i += 8
                    if head=="NNNN" and len(text)==4: break
                    # A header ends at the third hyphen after the plus sign.
                    if head=="ZCZC" and "+" in text and text.split("+",1)[1].count("-")==3: break
                found.append((start+at*width,text))
                at = stream.find(want,at+1)
    return found

def alike(a,b):
    """The same message, allowing for noise. A copy cut off early is compared over what it has."""
    return sum(x!=y for x,y in zip(a,b))<=max(1,min(len(a),len(b))//16)

def vote(column):
    """The character most copies agree on. A tie is left undecided, so the header fails to parse."""
    ranked = Counter(column).most_common(2)
    return "?" if len(ranked)>1 and ranked[0][1]==ranked[1][1] else ranked[0][0]

def readable(header):
    try: return bool(parse(header))
    except ValueError: return False

def apart(a,b):
    """Characters that differ, then the difference in length."""
    return sum(x!=y for x,y in zip(a,b)),abs(len(a)-len(b))

def agreeing(texts):
    """The most copies that are all alike. Among equals, the closest ones."""
    for n in range(len(texts),0,-1):
        sets = [s for s in combinations(texts,n) if all(alike(a,b) for a,b in combinations(s,2))]
        if sets: return min(sets,key=lambda s:[sum(x) for x in zip((0,0),*(apart(a,b) for a,b in combinations(s,2)))])

def settle(texts):
    """One message from up to three copies, or None if no two of them agree. Outvoted copies get no vote."""
    core = agreeing(texts)
    if len(core)==1<len(texts): return None
    options = []
    for size in sorted(set(map(len,core))):
        # A copy cut off early still votes on what it has. A longer one ran past a damaged end, so it doesn't.
        heard = [t for t in core if len(t)<=size]
        voted = "".join(vote([t[i] for t in heard if len(t)>i]) for i in range(size))
        options.append((readable(voted),sum(len(t)==size for t in core),size,voted))
    # A copy cut off early cannot shorten a whole one.
    return max(options)[3]

def split(texts):
    """Copies heard close together, shared out between broadcasts of up to three copies each.

    A copy that disagrees costs 2 (one cut off early doesn't disagree) and a broadcast heard only once costs 3, so an odd copy beside a matching
    pair is outvoted rather than reported, and more than three copies split where they fit best.
    """
    best = [((0,0,0),[])]   # cost, broadcasts, characters that differ
    for end in range(1,len(texts)+1):
        options = []
        for size in range(1,min(3,end)+1):
            part = texts[end-size:end]
            voted = settle(part)
            if voted is None: continue
            (cost,count,chars),before = best[end-size]
            cost += 3*(size==1)+2*sum(apart(t,voted)[0]>0 for t in part)
            chars += sum(sum(apart(t,voted)) for t in part)
            options.append(((cost,count+1,chars),before+[(voted,size)]))
        best.append(min(options,key=lambda o:o[0]))
    return best[-1][1]

def decode(samples,rate):
    """Distinct messages in order. `copies` says how many of the three were heard.

    `unclear` marks an alert that was heard but should not be trusted: its header does not read, a "?" stands
    where copies disagree, or it was heard once beside another single copy that says something else, or beside a near-equal message
    that would make up the same three copies.
    """
    groups = []
    for at,text in sorted(bursts(samples,rate)):
        if groups and at-groups[-1][-1][0]<rate*.25: groups[-1].append((at,text))
        else: groups.append([(at,text)])
    # One vote per burst: the longest reading that the most clock phases agree on.
    heard = []
    for group in groups:
        texts = [t for _,t in group]
        heard.append((group[0][0],max(set(texts),key=lambda t:(texts.count(t),len(t)))))
    # Copies follow each other within seconds. One such run can still hold more than one broadcast.
    runs = []
    for at,text in heard:
        if runs and at-runs[-1][-1][0]<rate*6 and runs[-1][-1][1][:4]==text[:4]: runs[-1].append((at,text))
        else: runs.append([(at,text)])
    out = []
    for run in runs:
        parts = split([t for _,t in run])
        for i,(message,copies) in enumerate(parts):
            beside = parts[max(0,i-1):i]+parts[i+1:i+2]
            # Near-equal messages with three copies between them are one broadcast whose copies disagree.
            torn = any(copies==c==1 or copies+c<=3 and alike(message,other) for other,c in beside)
            doubt = message.startswith("ZCZC") and (not readable(message) or torn)
            out.append(dict(message=message,copies=copies,**(dict(unclear=True) if doubt else {})))
    return out

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("wav",help="16-bit mono audio")
    a = p.parse_args()
    for m in decode(*read_wav(a.wav)):
        try: m["fields"] = parse(m["message"]) if m["message"].startswith("ZCZC") else None
        except ValueError as e: m["error"] = str(e)
        print(json.dumps(m))

if __name__=="__main__": main()
