"""Weekly response rates, follow-ups and profile matches, read from the tracker's own records."""
import datetime as dt

# Any of these after applying is an answer, including a refusal. Withdrawing is not.
ANSWERS = ("recruiter_screen","interview","offer","rejected")

def weekly(tracker,asof):
    """Applications grouped by the week they were sent, and how many had been answered by asof."""
    dt.date.fromisoformat(asof)
    applied,answered = {},set()
    for key,stage,at in tracker.db.execute("SELECT job_key,stage,at FROM events WHERE at<=? ORDER BY id",(asof,)):
        if stage=="applied": applied[key] = at
        elif stage in ANSWERS and key in applied and at>=applied[key]: answered.add(key)
    weeks = {}
    for key,at in applied.items():
        day = dt.date.fromisoformat(at)
        w = weeks.setdefault((day-dt.timedelta(days=day.weekday())).isoformat(),[0,0])
        w[0] += 1; w[1] += key in answered
    return [dict(week_of=w,applications=n,answered=a,rate_pct=round(100*a/n)) for w,(n,a) in sorted(weeks.items())]

def followups(tracker,asof):
    """The tracker's due list in two groups: dated before asof, and dated on it. Later ones are in neither."""
    due = tracker.summary(asof)["followups_due"]
    return dict(overdue=[d for d in due if d["next_action_at"]<asof],due_today=[d for d in due if d["next_action_at"]==asof])

def profiles(job):
    """Which of the specialist, analyst and finance profiles a saved role fits. None is a fair answer."""
    title,family = job.get("title","").lower(),job.get("family")
    fits = dict(specialist=family=="specialist",analyst="analyst" in title or family=="systems",finance=family=="finance")
    return [name for name,yes in fits.items() if yes]
