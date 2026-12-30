"""What still stops a feature record. Used by process/check.py and by Atlas, so both give the same answer.

Pure: no files, no Git and no clock. The caller says what the agreed criteria are and which evidence can count.
"""
import re
import unicodedata


def identity(s):
    return s.strip().casefold() if isinstance(s,str) else ''


def person(s):
    """Compare names on letters and digits alone, so spacing, case and hidden characters do not hide a self-review."""
    return ''.join(c for c in unicodedata.normalize('NFKC',identity(s)).casefold() if c.isalnum())


def mapping(x):
    return x if isinstance(x,dict) else {}


# Every Google host, its storage and its short addresses. Many serve private files, and www.google.com can pass one on.
PRIVATE = re.compile(r"(^|\.)(google\.(com|(com?\.)?[a-z]{2})|googleusercontent\.com|googleapis\.com|translate\.goog|goo\.gl|forms\.gle|g\.co)$")


def reference(s):
    """A path in the repository, or an HTTPS address that is not a private Doc and carries no sign-in. Never opened."""
    if not isinstance(s,str) or len(s)>300:
        return False
    # Plain host names only. A browser reads an encoded, accented or backslashed host as another one than it looks like.
    if url := re.fullmatch(r"https://([a-z0-9-]+(?:\.[a-z0-9-]+)*)\.?(?::[0-9]{1,5})?/[^\s?#\\]+",s,re.I|re.A):
        return not PRIVATE.search(url[1].lower())
    return bool(re.fullmatch(r"[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)*",s)) and ".." not in s.split("/")


def blockers(record, head, ids, base, spec_ok, evidence, release=False):
    """ids and base are the agreed criteria and baseline, spec_ok says the spec text lists exactly those."""
    r = mapping(record)
    errors = []
    for key in ('request','scope','exclusions','author','demo','rollback_plan','handoff'):
        if not identity(r.get(key)):
            errors.append(key)
    if not isinstance(r.get('tasks'),list) or not r['tasks']:
        errors.append('tasks')
    if not re.fullmatch('[a-f0-9]{12,64}',identity(head)) or r.get('commit') != head:
        errors.append('implementation')
    if not ids or not spec_ok:
        errors.append('spec')
    if not base or r.get('baseline') != base:
        errors.append('baseline')
    criteria = mapping(r.get('criteria'))
    if not ids or set(criteria) != ids or not all(map(identity,criteria.values())):
        errors.append('criteria')
    review = mapping(r.get('review'))
    by = person(review.get('by'))
    if (not by or by == person(r.get('author')) or review.get('commit') != head
            or review.get('approved') is not True or not evidence(review.get('evidence'))):
        errors.append('independent review')
    changes = r.get('deviations')
    if not isinstance(changes,list) or any(not isinstance(d,dict) or not identity(d.get('reason'))
            or d.get('owner_accepted_commit') != head or not evidence(d.get('evidence')) for d in changes):
        errors.append('unresolved deviations')
    for key in sorted(ids):
        result = mapping(mapping(r.get('checks')).get(key))
        if (not identity(result.get('actual')) or not evidence(result.get('evidence'))
                or result.get('commit') != head or result.get('status') != 'pass'
                or result.get('environment') not in (['live'] if release else ['live','simulation'])):
            errors.append(key)
    if r.get('owner_accepted_commit') != head:
        errors.append('owner decision')
    if release:
        prior = mapping(r.get('deployment')).get('prior_commit')
        for key in ('deployment','rollback'):
            event = mapping(r.get(key))
            target = event.get('commit')
            if (not evidence(event.get('live_evidence')) or
                (key == 'deployment' and target != head) or
                (key == 'rollback' and (event.get('from_commit') != head or target != prior or identity(head).startswith(identity(target))
                 or not re.fullmatch('[a-f0-9]{12,64}',identity(target))))):
                errors.append(key)
    return errors
