# Employers' own careers sites

*Last edited 1 January 2027.*

*State: development. Waits for the independent review, the update and the sites on the owner's list.*

## JOB-29 v1

1 January 2027. Many employers whose hiring system Atlas may not read also show their jobs at a site of their own, with a list made for search engines. Follows [JOB-07](JOB-07.md) and [JOB-20](JOB-20.md).

**Outcome.** The owner adds such a site by its link, and a fetch brings its jobs whose titles fit.

**Affected files.** New: atlas/job_careers.py and atlas/test_job_careers.py. Changed: job_sources.py, job_fetch.py, job_places.py, job_records.py, the employers page and the guides.

**Exclusions.** Only a site whose robots.txt allows it and whose terms do not forbid it: the owner, or who adds it, reads the terms first. No site of a hiring system that has a reader of its own, and no job search site. No cookies, sign-in, browser or other way past a refusal or a check. No new table or dependency.

1. CAREERS-1. The list. Atlas reads robots.txt, then the feed that the link names, or the sitemaps that robots.txt names, or `/sitemap.xml`, all on the same host.
2. CAREERS-2. Rules. What robots.txt does not allow for Atlas is not asked. Its pause between requests is kept, and a site that asks for more than 15 seconds is not read.
3. CAREERS-3. Only what fits. A job is judged first by the title in its address or feed, and one number under several titles is not taken for one posting. Only then is its page read, the newest first and within the limits of a run.
4. CAREERS-4. A job's page. The title, places, day, pay and text come from the schema.org JobPosting data on it, or, where a site built by Phenom leaves that out, from the job data the page holds for itself. A page with neither, or one that does not answer, is left out and counted, and after three that do not answer the rest wait.
5. CAREERS-5. A feed holds whole postings, so no page is read. A feed can name one posting once for each of its places: entries with one number and one title are one posting with all those places, and a job held under any of them is the same job.
6. CAREERS-6. A refusal. After a 401, a 403, a 202 or a check for automated visitors Atlas leaves that host alone for 30 days and says so.
7. CAREERS-7. Only a public https site, with no redirect, port or address inside the home. Its lists and pages are read only in so much, and a site whose robots.txt is longer than Atlas reads is not read.
8. CAREERS-8. Adding. A link to such a site with careers or jobs in its name is understood on the employers page. One job on two lists is one job, by employer, title and place.

**Checks.** atlas/test_job_careers.py for CAREERS-1 to 8, with made-up sites.

**Rollback target.** Revert the implementation commits, after taking these sites off the list.
