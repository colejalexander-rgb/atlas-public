# Atlas reads more employers' job sites

*Last edited 1 January 2027.*

*State: installed. Waits for a first look at Rippling and iCIMS, which could not be read from the cloud.*

## JOB-11 v1

31 December 2026. Adds sources to [JOB-07](JOB-07.md) version 3, whose rules FETCH-1 to FETCH-12 all hold here. Part of CONTINUITY-01, for roadmap G2. The owner asked for it on 30 December 2026: more employer job sites, with the readers of the older app. Owner acceptance is pending.

**Outcome.** Employers on eight more hiring systems are read as the others are: iCIMS, UKG (`ultipro` in the lists), Oracle Recruiting, ADP Workforce Now, Paylocity, Rippling, NEOGOV and Taleo Business Edition. The page then stops counting them as not read by Atlas yet.

**Starting point.** Code: defeff2. The older app reads all eight. Its readers were ported, not used as they are, because they follow redirects, take addresses from answers and search strangers' pages with patterns that a hostile page can make slow.

**Affected files.** atlas/job_sites.py and atlas/test_job_sites.py, both new. Small changes in atlas/job_sources.py, atlas/job_fetch.py and atlas/job_records.py. The registers and guides.

**Exclusions.** No sign-in, key, cookie or browser. No new employer: the lists stay the owner's own. No change to the page, the rules or the rating. A ninth system of the older app, PeopleSoft, needs cookies, a redirect and an address outside any known vendor, which FETCH-3 rules out. It is left for a decision of its own.

1. SITE-1. Same posting, same ID. Each posting gets the ID the older app gives it, so a copy and a fetch bring one posting with one decision.
2. SITE-2. The owner's address is checked. An employer's address or short name must be one of that system's own, in https, with the part that names the employer. Anything else is refused by name when the lists are saved. In a list saved before, such an employer is counted as not read, and the others are read. An address found in an answer is asked only when it is on the employer's own board at the same host, and redirects are not followed.
3. SITE-3. The rules judge the title and place first, and the full posting is read only for what they keep, within the 40 a run of JOB-07. A full posting without a text that Atlas can find, or that sends Atlas elsewhere, is left out alone and counted. A refused request loses the source for that run, as FETCH-4 says.
4. SITE-4. A posting is marked as no longer listed only when its board was surely read in full: every page came, and the site's own count was reached where it gives one. Where that cannot be known, nothing is marked. One employer's reading never marks another employer's postings, so where two in the lists cannot be told apart, nothing is marked.
5. SITE-5. Pages from strangers are read in time that grows with their length only. A changed or broken page gives "answer not readable" or a count of what was left out, and no record is lost.
6. SITE-6. Pay by the hour, day, week or month is counted by the year. An unknown unit gives no pay.

**Different from the older app, on purpose.** What FETCH-3 asks, as above. A posting whose full text cannot be found is left out and counted instead of kept without text.

**Checks.** atlas/test_job_sites.py, with made-up employers and answers in the shape the older app's readers and tests describe. Real sites have to be read once before this counts as live.

**Rollback target.** Revert the implementation commit. The fetched postings stay, and the employers count as not read again.

## JOB-11 v2

31 December 2026. **The owner said yes to it on 30 December 2026**, asked because it loosens FETCH-3 of [JOB-07](JOB-07.md) for one kind of site. SITE-1 to SITE-6 and everything else in version 1 stay as they are.

**Outcome.** An employer that runs its own PeopleSoft job search is read too. The owner names its address and the name its postings are kept under. Neither is in this repository.

**What is loosened, and for this system only.** Such a search sits on the employer's own host, not at a vendor. Its short link redirects to the search, and the search works with cookies.

**Exclusions.** No sign-in, no key, no browser. No other site may redirect or set cookies.

**Affected files.** atlas/job_sites.py, atlas/job_sources.py, atlas/job_fetch.py, atlas/job_records.py and atlas/test_job_sites.py.

7. SITE-7. One host. Atlas talks https only to the host in the owner's list, which must be a name without a port, not a number and not one of the usual names of a home network. Before each reading the name must lead to public addresses only, and the connection goes to an address that was checked ([SAFE-06](SAFE-06.md)). At most 5 redirects are followed for a page, each only when it stays on that host in https. Cookies are kept in memory for one reading, of the list or of one posting, sent to that host only and then forgotten.
8. SITE-8. The owner's own name for the site. An entry with `system` set to `peoplesoft` keeps its postings under the name in `ats`, which may not be the name of a site Atlas already reads, nor stand for two sites. So a copy from the older app and a fetch bring one posting with one decision.

**Known limit.** A name that changes where it leads between that check and the request is not caught. Only the owner's sign-in can save the lists, and the answers are only ever read as job postings.

**Rollback target.** Revert the implementation commit. The employer counts as not read again, and its postings stay.
