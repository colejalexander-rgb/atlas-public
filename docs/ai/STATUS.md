# What Atlas can do and what is open

*Last edited 1 January 2027.*

<!-- Built by tools/status.py from the line under the date of each spec. Edit that line, then run: python tools/status.py --write -->

Everything here is built and merged unless it says planned. What the owner's own copy holds is in the private notes.

- **installed**: on the owner's desktop
- **off**: on the desktop, or ready for it, and waits for the owner to switch it on
- **practice**: works on made-up data, with nothing real behind it yet
- **development**: about how Atlas is built and tested, not something to use
- **aside**: works and is set aside for now
- **planned**: agreed and not finished

## Job Search

| Spec | What | State | Waits for |
|---|---|---|---|
| [JOB-02](specs/JOB-02.md) | Overdue and due-today follow-ups | practice | The owner's decision on the demo |
| [JOB-03](specs/JOB-03.md) | Atlas judges a posting by the older Job Search app's rules | installed |  |
| [JOB-04](specs/JOB-04.md) | Atlas keeps the owner's Job Search records | installed |  |
| [JOB-05](specs/JOB-05.md) | The Job Search screen | installed |  |
| [JOB-06](specs/JOB-06.md) | Changing a Job Search decision | installed | The owner's own use |
| [JOB-07](specs/JOB-07.md) | Atlas fetches new job postings | installed | A look at every source. Workday refuses automated visitors, so the older app still reads it |
| [JOB-08](specs/JOB-08.md) | Atlas's own job search compared with the older app | installed | A week of both apps side by side on the owner's lists |
| [JOB-09](specs/JOB-09.md) | A rating by rules for postings Atlas finds itself | installed | The owner's yes to the rating settings, after a trial on a copy of them |
| [JOB-10](specs/JOB-10.md) | Atlas searches LinkedIn and Indeed | installed | A look at its first real run, then a week beside the older app |
| [JOB-11](specs/JOB-11.md) | Atlas reads more employers' job sites | installed | A first look at Rippling and iCIMS, which could not be read from the cloud |
| [JOB-12](specs/JOB-12.md) | A few jobs a day, one at a time, and where each application stands | installed | The owner's own use |
| [JOB-13](specs/JOB-13.md) | The limits of the job search can be changed on the page | installed | The owner's own use |
| [JOB-14](specs/JOB-14.md) | Apply with the closest resume, answers to copy and a follow-up note | installed | The owner's own use |
| [JOB-15](specs/JOB-15.md) | A posting the older app no longer brings leaves the open list | installed | A look at the first daily import |
| [JOB-16](specs/JOB-16.md) | Add a job yourself | installed | A first link read from the real sites |
| [JOB-17](specs/JOB-17.md) | A job that is listed again | installed | The owner's own use |
| [JOB-18](specs/JOB-18.md) | Get ready for an interview and judge an offer | installed | The owner's own use |
| [JOB-19](specs/JOB-19.md) | What gets answers | installed | The owner's own use |
| [JOB-20](specs/JOB-20.md) | Where Atlas looks for jobs can be changed on the page | installed | The owner's own use |
| [JOB-21](specs/JOB-21.md) | Employers can be picked from a public list | installed | The public list, fetched once by the installed copy |
| [JOB-22](specs/JOB-22.md) | A second list, of local jobs | off | The owner's yes to add the local part to the private settings, and one fetch |
| [JOB-23](specs/JOB-23.md) | Job Search with room for the jobs, and its settings in one place | installed | A week with the owner's own records |
| [JOB-24](specs/JOB-24.md) | Drafts for an application the owner picks | off | The owner's yes |
| [JOB-25](specs/JOB-25.md) | A weekly look at the direction of the job hunt | off | The owner's yes |
| [JOB-26](specs/JOB-26.md) | Towns, local jobs and hidden employers under Settings | installed | A look with the owner's own settings |
| [JOB-27](specs/JOB-27.md) | The limits beside the jobs, and one list without an end | installed | A look with the owner's own records |
| [JOB-28](specs/JOB-28.md) | Workday employers, asked for at a job search service | off | A yes to pay for the service, which the owner has not given |
| [JOB-29](specs/JOB-29.md) | Employers' own careers sites | development | The independent review, the update and the sites on the owner's list |
| [JOB-30](specs/JOB-30.md) | A score that means the chance of being hired, and how it is calculated | development | The independent review and the update |
| [JOB-31](specs/JOB-31.md) | One master record for every resume, with files and a kept copy | development | The update |
| [JOB-32](specs/JOB-32.md) | Where each fact comes from, and a job and a due follow-up on a phone | development | The independent review and the update |

## Finance

| Spec | What | State | Waits for |
|---|---|---|---|
| [FIN-01](specs/FIN-01.md) | Atlas keeps the finance records | installed |  |
| [FIN-02](specs/FIN-02.md) | What is owed, owned and spent | installed |  |
| [FIN-03](specs/FIN-03.md) | Bills, budget and runway | installed |  |
| [FIN-04](specs/FIN-04.md) | Bills, budget and runway on the page | installed |  |
| [FIN-05](specs/FIN-05.md) | The Finance screen | installed | The owner's word on closing an old account |
| [FIN-06](specs/FIN-06.md) | Live bank data | installed |  |
| [FIN-07](specs/FIN-07.md) | Changing finance records | installed | The owner's own use |
| [FIN-08](specs/FIN-08.md) | Run rate and daily spending | installed |  |
| [FIN-09](specs/FIN-09.md) | Run rate and daily spending on the Finance page | installed | The owner's own use |
| [FIN-10](specs/FIN-10.md) | Month by month, with the savings rate | installed | The owner's own use |
| [FIN-11](specs/FIN-11.md) | Loans until they are paid off, and the cash with them | installed | The owner's own use |
| [FIN-12](specs/FIN-12.md) | No missing weeks from a bank | installed | A real break at a real bank. A stuck bank that keeps sending old rows is not noticed yet |
| [FIN-13](specs/FIN-13.md) | Adding and changing loans | installed | The owner's own use |
| [FIN-14](specs/FIN-14.md) | Hotels and flights as spending | installed | The owner's own use |
| [FIN-15](specs/FIN-15.md) | Waiting for SimpleFIN when it is not ready | installed |  |
| [FIN-16](specs/FIN-16.md) | Typed balances and another income | practice | The update on the desktop |
| [FIN-17](specs/FIN-17.md) | The day the cash runs out, on Today | practice | Its merge and the update on the desktop |
| [SUBS-01](specs/SUBS-01.md) | Subscriptions and price rises | installed |  |
| [SUBS-02](specs/SUBS-02.md) | Subscriptions and price rises on the Finance page | installed | The owner's own use |

## Other apps

| Spec | What | State | Waits for |
|---|---|---|---|
| [BURBLE-01](specs/BURBLE-01.md) | Drop zone weather scores | installed |  |
| [BURBLE-02](specs/BURBLE-02.md) | Burble's settings and weather in Atlas | installed |  |
| [BURBLE-03](specs/BURBLE-03.md) | The Burble screen | installed | The owner's own use |
| [BURBLE-04](specs/BURBLE-04.md) | Burble's load boards | installed | A real board opened by the owner |
| [BURBLE-05](specs/BURBLE-05.md) | The directory of load boards | planned | The owner's use |
| [FOOD-01](specs/FOOD-01.md) | The Food app | off | The owner's press of the update, then their own kitchen |
| [GIG-01](specs/GIG-01.md) | Forecast against the finished shift | practice |  |
| [GIG-02](specs/GIG-02.md) | Atlas keeps the shift log | aside | The phone's offer reading, not specified yet |
| [GIG-03](specs/GIG-03.md) | The GigCheck screen | aside |  |
| [INCOME-01](specs/INCOME-01.md) | A place for income experiments, with stop rules | installed |  |
| [INCOME-02](specs/INCOME-02.md) | The resale test on a page | installed | 20 real items looked up |
| [INCOME-03](specs/INCOME-03.md) | What every income experiment shares | installed |  |
| [INCOME-04](specs/INCOME-04.md) | Income experiments that Atlas keeps | installed | The owner's own use |
| [INCOME-05](specs/INCOME-05.md) | Reading the government's surplus auctions | off | The owner's free key, then a first real answer |
| [INCOME-06](specs/INCOME-06.md) | The page Income experiments | installed | The owner's own use |
| [INCOME-07](specs/INCOME-07.md) | The strategy lab | off | The owner's switch |

## Status, services and alerts

| Spec | What | State | Waits for |
|---|---|---|---|
| [ALERT-01](specs/ALERT-01.md) | A message on the phone when something breaks | off | The owner turning alerts on, then a message on the real phone. If Apple refuses the contact address in atlas/push.py, choose another neutral one |
| [ALERT-02](specs/ALERT-02.md) | An email when the computer itself is off | installed | A real night off that stays quiet |
| [DASH-01](specs/DASH-01.md) | Atlas Development dashboard | installed | The first real feature recorded in it |
| [MON-01](specs/MON-01.md) | Server monitoring on Status | off | The update and the drive reader on the server |
| [PAGE-01](specs/PAGE-01.md) | Only real things on the page | installed | A look at the rest of the page on the owner's copy |
| [SERV-01](specs/SERV-01.md) | Services list and history | installed |  |
| [SERV-02](specs/SERV-02.md) | Notices when a listed service stops | installed | Readings from the older apps, if any stay in use |
| [SERV-03](specs/SERV-03.md) | Readings from the listed apps | practice | A list of real apps. Its schedule is for Linux only |
| [SERV-04](specs/SERV-04.md) | How often each app is used | practice | One real app that uses it |
| [SERV-05](specs/SERV-05.md) | Atlas's own timed jobs on Services | installed | The four jobs seen over a night off |

## Home network

| Spec | What | State | Waits for |
|---|---|---|---|
| [NET-01](specs/NET-01.md) | Home network blocking and monitoring | aside | A computer that is always on. NextDNS took its place for now |
| [NET-02](specs/NET-02.md) | Blocked counts from NextDNS | off | The owner's yes, a key and one task |

## Backups and updates

| Spec | What | State | Waits for |
|---|---|---|---|
| [HOME-01](specs/HOME-01.md) | One home checklist | installed | Steps 6, 7 and 9 of HOME.md |
| [INSTALL-01](specs/INSTALL-01.md) | Guided Windows inventory and installation rehearsal | installed |  |
| [NEWS-01](specs/NEWS-01.md) | What's new in Atlas | practice | The update on the desktop |
| [ONE-01](specs/ONE-01.md) | Bringing back one app from a backup | installed | A rehearsal on Windows, on a copy of the installed database |
| [SAFE-01](specs/SAFE-01.md) | A backup that catches up and shows its age | installed | One night off, a late backup seen on Status, and sleep and wake |
| [SAFE-02](specs/SAFE-02.md) | An encrypted copy in Google Drive | aside | The owner's word, a password and a Google connection |
| [SAFE-03](specs/SAFE-03.md) | Is the backup in Google Drive, without AI | off | The owner to set it up at Google |
| [SAFE-04](specs/SAFE-04.md) | Hourly copies from a Linux server to Google Drive | off | The owner to sign in at Google on the server |
| [SAFE-05](specs/SAFE-05.md) | Timers on the Linux server | off | The move to the server |
| [SAFE-06](specs/SAFE-06.md) | Tighter limits after the move to the server | development | The install on the server |
| [UPDATE-01](specs/UPDATE-01.md) | Atlas keeps itself on main | installed | A look at the first update it makes by itself |

## The page and signing in

| Spec | What | State | Waits for |
|---|---|---|---|
| [CHAT-01](specs/CHAT-01.md) | One chat for more than one AI | off | The owner's own sign-in and one made-up message. Claude waits for Anthropic |
| [CHAT-02](specs/CHAT-02.md) | The chat's page | off | The owner's own sign-in and one made-up message |
| [FRAME-01](specs/FRAME-01.md) | An open app has the window | installed | The owner's look on the desktop and the iPhone |
| [ORBIT-01](specs/ORBIT-01.md) | The Orbit redesign | installed | A look on the real iPhone |
| [SIGN-01](specs/SIGN-01.md) | Signing in with a passkey | installed |  |
| [UI-01](specs/UI-01.md) | Screen checks and high-impact fixes | installed | A look on the real iPhone |

## Agents

| Spec | What | State | Waits for |
|---|---|---|---|
| [ADVISE-01](specs/ADVISE-01.md) | Advisors that are asked rarely | off | A private word list on the installed copy and the owner's agreement |
| [AGENT-01](specs/AGENT-01.md) | Implement, review and retry within limits | installed |  |
| [BOX-01](specs/BOX-01.md) | Every agent works in a sandbox | practice | A trial of the whole sandbox on the desktop |
| [BOX-02](specs/BOX-02.md) | The record of a job shows all it did | practice | A first real job recorded this way |
| [CHECK-01](specs/CHECK-01.md) | A check uses the allowance too | practice | Real readings, to measure how large a check is next to a job |
| [CREW-01](specs/CREW-01.md) | Agents with switches and a changeable provider | practice | The owner's decision on the shares |
| [CREW-02](specs/CREW-02.md) | Setting up agents on the page | practice |  |
| [FUEL-01](specs/FUEL-01.md) | Fuel gauge for the weekly allowance | practice | The owner's decision on the percentages, then a real account |
| [FUEL-02](specs/FUEL-02.md) | The fuel gauge on the page | practice | Real readings, for a chart of past weeks |
| [FUEL-03](specs/FUEL-03.md) | Automatic readings of the weekly allowance | off | One reading of each account compared with its usage page |
| [GATE-01](specs/GATE-01.md) | One way out of the sandbox, to one AI provider | practice | Limits and a long job. One real job ran by hand on 30 December 2026 |
| [GATE-02](specs/GATE-02.md) | The real program, rehearsed without an account | practice |  |
| [GATE-03](specs/GATE-03.md) | Switching Claude on behind the gateway | off | The account's usage page compared with Atlas. Runs by hand only |
| [GIVE-01](specs/GIVE-01.md) | Giving an agent a job on the page | practice |  |
| [LINE-01](specs/LINE-01.md) | A ticket that passes from role to role | installed | A real job that is sent back |
| [LINE-02](specs/LINE-02.md) | The Software Architect, and the owner's own words on a result | practice | The update on the desktop and a first real ticket |
| [LINE-03](specs/LINE-03.md) | The Test Engineer, who writes the tests before the work | practice | Its review, the update on the desktop and a first real ticket |
| [LINE-04](specs/LINE-04.md) | Accepted work becomes a pull request | off | Its review, the update on the desktop and the owner's own key for GitHub |
| [LOOP-01](specs/LOOP-01.md) | The loop that keeps the agents working | installed |  |
| [MAP-01](specs/MAP-01.md) | The agent map: who said what to whom | practice |  |
| [MAP-02](specs/MAP-02.md) | The agent map on the page | practice |  |
| [MAP-03](specs/MAP-03.md) | Agents in the search | practice |  |
| [NOTES-01](specs/NOTES-01.md) | What a Product Owner knows about its app | development | Its review |
| [OWN-01](specs/OWN-01.md) | Custom agents: written, tried, put in use, taken back | practice |  |
| [OWN-02](specs/OWN-02.md) | Custom agents on the page | practice |  |
| [OWN-03](specs/OWN-03.md) | The checker follows the owner's words | practice | A real provider's read-only setting |
| [OWN-04](specs/OWN-04.md) | Second opinions on the page | practice |  |
| [OWNER-01](specs/OWNER-01.md) | A Product Owner that remembers its area | off | The owner's yes to the fields that are sent, a private word list and a loop that may start a real AI |
| [POOL-01](specs/POOL-01.md) | Concurrent workers on a shared desktop | practice | A real gaming sensor and measurements on the desktop |
| [PROOF-01](specs/PROOF-01.md) | A pass shows that the tests ran | practice | A project's own tests on the owner's computer |
| [READ-01](specs/READ-01.md) | Agents read the text of their jobs | practice |  |
| [STICK-01](specs/STICK-01.md) | Agents that write little to the disk | off | LINE-04, its reviews and the owner's press |
| [TEAM-01](specs/TEAM-01.md) | The Software Developer and Code Reviewer | installed | More real jobs than the first |
| [TEAM-02](specs/TEAM-02.md) | A real run reads as real | practice | A first real run, to see it marked as real |
| [TEAM-03](specs/TEAM-03.md) | The real Claude in the loop | installed | More real jobs than the first |

## Development

| Spec | What | State | Waits for |
|---|---|---|---|
| [ARCH-01](specs/ARCH-01.md) | Architecture audit and one duplication removed | development |  |
| [DEPS-01](specs/DEPS-01.md) | Update proposals for outside code | development | A first monthly round |
| [DEV-01](specs/DEV-01.md) | Atlas as a software development platform | planned | Atlas's own checks for private projects, agents on real projects, and releases with a way back |
| [DEV-02](specs/DEV-02.md) | Real pull requests on the Development screen | installed | A look at the page on the iPhone with real data |
| [DEV-03](specs/DEV-03.md) | A starting template for new projects | development | The first real project |
| [DOCS-01](specs/DOCS-01.md) | Short documents that stay correct | development | The first weekly read and the owner's look at the result |
| [DOCS-02](specs/DOCS-02.md) | Folders that say what they hold | development | The owner's look at the result |
| [MEM-02](specs/MEM-02.md) | Session recovery and safe corrections | development |  |
| [REF-01](specs/REF-01.md) | The code made easier to change | development |  |
| [SAFARI-01](specs/SAFARI-01.md) | The page in Safari's engine | development | A real iPhone: keyboard, date pickers, notch and the Home Screen |
| [SPEED-01](specs/SPEED-01.md) | Fast with years of data | installed |  |
| [SPEED-02](specs/SPEED-02.md) | Finance saves quickly with years of data | planned | A second reader |
| [SPEED-03](specs/SPEED-03.md) | Holding up after years, on a full disk and after a cut | planned | A second reader |

## Agreed in a shared page

| Spec | What | State | Waits for |
|---|---|---|---|
| [JOB-01](SPEC.md#job-01-v1) | Weekly response rates | practice | An independent audit |
| [SYNC-03](SHARED-MEMORY.md) | Personal memory shared by ChatGPT and Claude | installed | A try in the phone apps |
| [DESKTOP-01](SPEC.md#desktop-01-v2) | Atlas hosted on the Windows desktop | installed | Steps 6, 7 and 9 of HOME.md |
| [CONTINUITY-01](SPEC.md#continuity-01-v1) | Atlas takes over the owner's older software | planned | The older apps to be retired one at a time |
| [LOC-01](SPEC.md#loc-01-v5) | Lines of code over time | installed |  |
| [AG5a](SPEC.md#ag5a-local-reports-v1) | Reports on AI use | installed | A comparison with the providers' own records |
| [P0](SPEC.md#p0-v1--28-december-2026) | The rules for accepting a change | development |  |
