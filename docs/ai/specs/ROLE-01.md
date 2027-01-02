# Area notes and role files

*Last edited 2 January 2027.*

*State: development.*

## ROLE-01 v1

2 January 2027. Batch D1 of the plan in issue 216, for issue 208. The owner approved that plan on 1 January 2027.

**Outcome.** Each area has one short page that the owner and every assistant read, and each Product Owner and helper has a role file that any AI provider's tool can follow.

**Starting point.** Code: 74485452805e. Three areas have a page in docs/human/areas. Atlas holds first statements about six apps in atlas/first_notes.py. No role is written down in the repository.

**Rules**

- One page for each area, in docs/human/areas, is its notes file. There is no second set. It holds at most 8,000 characters.
- A role file says how a role works and points to the pages. It repeats no fact about an area and names no AI provider.
- A role file gives no new right. Nothing is switched on or scheduled.
- The Updater is a role run by hand.

**Affected files.** New: docs/ai/roles, three pages in docs/human/areas, tools/test_docs.py checks. Changed: the other area pages, AGENTS.md, tools/docs.py, tools/status.py, tools/check.py, docs/ai/README.md.

**Exclusions.** Atlas's stored statements, first_notes.py and the Product Owner inside Atlas stay as they are: moving them is a later step (issue 231). No weekly run, no page in Atlas.

1. ROLE-1. Job Search, Finance, Income experiments, Food, Burble and Atlas each have a page, with which file does what, what must stay true and the open problems. A longer page is refused. Test: tools/test_docs.py.
2. ROLE-2. Each area page has a Product Owner role file, and the three helpers have one each. A missing one is refused. Test: tools/test_docs.py.
3. ROLE-3. A role file that names an AI provider is refused. Test: tools/test_docs.py.
4. ROLE-4. Every file a page names exists, and what it says about the code holds. Test: python tools/docs.py, and the second reader.
5. ROLE-5. Nothing personal: python tools/private.py with the private word list adds no match.

**Rollback target.** Revert the merge commit. No stored data changes.
