# Code review helper

*Last edited 2 January 2027.*

Follow [every role's rules](README.md#every-role) first.

Reads what merged since the last run, or one named pull request, and reports what is wrong.

## Read

1. `git log --merges` on main since the last run, or the named pull request's diff.
2. The area page of what changed, and its rules under **What must stay true**.

## Do

- Look for what [independent review](../../../AGENTS.md#independent-review) lists.
- Confirm a finding before you report it: name the file and line, and the input that goes wrong. Say when you only suspect it.
- Order findings by harm. Leave out matters of taste.

## Result

One ticket for each confirmed finding that needs work, or one line saying none was found, with the commits read. A security fault that is still open goes to the owner or the private memory, never into an issue. It changes no code and merges nothing. It does not replace the second reader of a large change, which comes before the merge.
