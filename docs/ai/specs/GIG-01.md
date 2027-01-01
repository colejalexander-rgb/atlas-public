# Forecast against the finished shift

*Last edited 31 December 2026.*

*State: practice.*

## GIG-01 v1

28 December 2026. Roadmap G3, "Compare forecast with actual earnings, hours and mileage". Proposed scope. Owner acceptance is pending.

**Outcome.** In Atlas, under Apps > GigCheck, Cole types what a shift was expected to bring and what it really brought, and sees the difference in pay, miles and minutes.

**Starting point.** Code: 7a3bafe. `compare` in gigcheck/core.js already works out the gaps and is tested in gigcheck/test.js. The page already carries that code for the offer check, but no screen uses `compare`.

**Affected files.** atlas/index.html and atlas/test_ui.cjs, atlas/test_page.py. gigcheck/core.js and its copy stay as they are.

**Exclusions.** Nothing typed is sent or stored. No link to accepted offers or logged shifts, no vehicle cost, hourly rate or tax in this comparison, no live app.

1. GIG-1. Forecast pay 30.50, miles 28, minutes 60. Actual pay 28, miles 34.5, minutes 75. Expect pay $2.50 less than forecast ($28.00 against $30.50), 6.5 more miles (34.5 against 28) and 15 more minutes (75 against 60). With the two sides swapped, expect $2.50 more, 6.5 fewer and 15 fewer. With equal sides, each of the three says it is the same as forecast. No request leaves the page. Test: atlas/test_ui.cjs.
2. GIG-2. An empty field, a negative number, three decimals or zero minutes gives a message that names that field and says what to enter. No figure from an earlier answer stays, and the words undefined and NaN and a made-up zero never show. Zero pay and zero miles are real values and are accepted. Test: atlas/test_ui.cjs.
3. GIG-3. The form is drawn on the GigCheck page next to the offer check, with a visible label on each of six fields, the same full-width fields as the offer check and a number keypad on a phone. The offer check and the labels its browser check looks for keep working. Tests: atlas/test_page.py and atlas/test_ui.cjs. Layout in a browser is checked separately and is unverified until then.

**Rollback target.** Revert the implementation commit. There is no data to restore.
