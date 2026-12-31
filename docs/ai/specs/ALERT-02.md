# An email when the computer itself is off

*Last edited 31 December 2026.*

*State: installed. Waits for a real night off that stays quiet.*

## ALERT-02 v1

30 December 2026. Requested by the owner on 30 December 2026: an alert when the desktop itself is off, ready except for the account. The desktop is sometimes off at night on purpose, and that has to be allowed for. Refines NET-01 and ALERT-01. Owner acceptance is pending.

**Outcome.** When the desktop stops during the day, an email says so about 20 minutes later. A planned night off sends nothing.

**Starting point.** Code: defeff25. Atlas and its iPhone alerts stop with the computer. linux/checkin.py checks in with an outside service, but it is made for a Linux host that is always on, and would write after every night off.

**How it works.** The service has one check, with a period of 16 hours and a grace time of 20 minutes. Each run sends "all is well". By day it then sends "a job has started", and the service expects the end of a job within the grace time. The next run sends that end first. By night nothing is started, so silence is allowed for the whole period.

**Why not otherwise.** A message at shutdown can fail in the seconds Windows allows, and pausing a check needs a key that can change the whole account. A plain check with a long grace time would tell a daytime failure half a day late. A calendar of expected hours would write whenever the computer starts late in the morning.

**Affected files.** New: install/desktop_checkin.py and install/test_desktop_checkin.py. Reused: the address rules and the check-in of linux/checkin.py, the file check of linux/dns_reporter.py. Changed: HOST.md and the guides.

**Exclusions.** No account is made, nothing is scheduled or installed, no text message, no paid plan, no check of Atlas itself, no shutdown or control of the computer, no new dependency.

1. OFF-1. By day. After a check-in from 8:00 to 20:00, silence of 20 minutes sends one email. The next check-in sends the one that says it is back.
2. OFF-2. By night. After a check-in outside those hours, silence sends nothing for 16 hours and 20 minutes, and one email after that. The hours can be changed.
3. OFF-3. The address is a secret. It is in a file that only the owner can read, outside the repository. It is never printed or logged, also when the file is wrong, and never sent anywhere through a redirect. A file that others can read is refused.
4. OFF-4. Nothing else leaves. The request holds no name, reading or error text.
5. OFF-5. A failure is seen. An address the service does not know, a refusal or no internet ends the run with an error and a line in the log, and starts nothing at the service. A passing fault is tried again.
6. OFF-6. Trying it. `--print` says what would be sent, and sends and writes nothing.
7. OFF-7. Guide. HOST.md has the settings of the check, the exact lines, a test with a real email, what the service learns and how to undo it.

**Limits.** A computer that stops in the evening or at night is told the next day. The service cannot tell a computer that is off from one that sleeps, is signed out or has no internet.

**Rollback target.** Remove the task, the check and the address file, then revert the implementation commit. No record of Atlas changes.
