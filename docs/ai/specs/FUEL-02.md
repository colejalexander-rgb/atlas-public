# The fuel gauge on the page

*Last edited 31 December 2026.*

*State: practice. Waits for real readings, for a chart of past weeks.*

## FUEL-02 v1

29 December 2026. From Cole's request on 28 December to "include systems that will measure and estimate usage to ensure we don't run out before reset". FUEL-01 built the measuring and left the page for later. Owner acceptance is pending.

**Outcome.** The Usage section shows for each AI provider how much of the week agents may use now, why, and whether the week lasts until its reset. The owner can switch the gauge and set what is kept.

**Starting point.** Code: CHECK-01 (pull request 66). Atlas already works all of this out and sends it to the page, which ignores it.

**Rules**

- The page shows Atlas's figures and works out none of its own. What Atlas does not know reads unknown, never zero.
- An estimate is called an estimate, and a guess a guess.
- Atlas checks every change of a setting again.

**Affected files.** atlas/index.html, new atlas/smoke_fuel.py, atlas/test_page.py, verify.py and the Human Read-Me. No change to the server.

**Exclusions.** No automatic reading of an account, no chart of past weeks, no real provider.

1. FUEL-10. Each provider shows whether agents may start now and why, what is left by the last reading, what is kept, what agents may use, when the week resets, what a job counts as and whether that is measured, and the forecast. With the gauge off it says so and claims nothing is held. Test: atlas/smoke_fuel.py.
2. FUEL-11. The owner switches the gauge and changes the three amounts kept, and a refusal says why beside the button. A read-only sign-in sees the figures and no controls. Test: atlas/smoke_fuel.py.
3. FUEL-12. A reading typed in on the page can hold the five-hour limit, and the gauge acts on it. Test: atlas/smoke_fuel.py.

**Rollback target.** Revert the implementation commits. Nothing new is stored.
