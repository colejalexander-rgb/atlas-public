# An open app has the window

*Last edited 31 December 2026.*

## FRAME-01 v1

31 December 2026. Requested by the owner on 31 December 2026: "when i click to open the app, atlas UI still takes up %40 of the screen on desktop", no Settings tab is in sight to configure an app, "atlas and each app will have their own settings", and "build it so you can get to atlas settings from app settings, and vice versa". The owner saw a picture of the new layout beside the old one and said "app screen looks much better". Refines ORBIT-01 (ORB-2, ORB-3, ORB-14), UI-01 and PAGE-01. Owner acceptance in use is pending.

**Outcome.** An app opened in Atlas gets nearly the whole window, on a desktop and on a phone. One slim bar leads back to Atlas, to the other apps and to the agents. Every app has its settings under one tab with that name, Atlas has a Settings section, and each leads to the other.

**Starting point.** Code: 7b4ade9. On a window of 1440 by 900 the content of Job Search begins 387 pixels down and 105 from the left, and has about half of the window. On a phone it begins at about 387 of 844. Settings of Atlas are spread over Status, Records and the search. Those of Finance and Income experiments stand between their records.

**Affected files.** atlas/index.html, atlas/page (the new 165-bar.js, 255-settings.js and 170-app.css, and the parts of the apps whose forms move), atlas/sections.py, atlas/browser_case.py, the browser checks, DESIGN.md and the guides.

**Reuse.** The sections, the list of apps, the state box, the stop switch and the agents panel are the ones Atlas had. They are placed differently in an app and not built twice. The forms of the bank, the usual costs and the auctions move and are not copied. Those of Finance that change a figure stay beside it, and Settings opens them there. No new package.

**Exclusions.** No new setting, permission, address or stored record. Nothing about what a sign-in may read or change. The inside of Job Search and its Settings tab are work of their own, which use this frame. The card of the Product Owner stands last in Job Search until that tab takes it. Setting automatic updates, agents and backups stays beside what they change, and Settings only leads there.

### The bar

1. FRAME-1. The window. In every app the content begins at most 72 pixels down at every width from 320 to 1920, and has the full width but for a margin of 24 pixels, up to 1880. The app's name stands in the bar and its own tabs beside it from 1100 pixels, below it on a smaller window.
2. FRAME-2. One press away. The Atlas menu with all sections, colors and Disconnect, the other apps under the name of the open one, the search and the agents. On a phone the sections stay along the bottom. What opens lies over the app and does not move it. Outside an app nothing changes, also not the owner's choice to fold the menu.
3. FRAME-3. Put away. One is open at a time. Its button, Escape, Back and a press elsewhere close it and leave the app as it was. After Escape the keyboard is on the button that opened it.
4. FRAME-4. The state. The bar shows the state of the computers with a shape and a color, and its word where there is room. A press shows the lines behind it and what is real. A screen reader is told of a change as before. The section pages show the box as before.
5. FRAME-5. Stop. Stop all work is in the bar, one press as before. It stays there. While work is stopped or an approval waits, the reason and its buttons take a row above the app, the app moves down for it, and from 700 pixels the row stays in sight when the page is scrolled.
6. FRAME-6. Answers. What Atlas answers to a press is shown over the app for eight seconds. That Atlas is away is shown so once, and stays in a line below the app.
7. FRAME-7. Reach. Each control in the bar is at least 44 by 44 pixels, has a name, and stands on no other. Nothing scrolls sideways.

### Settings

8. SET-1. Atlas's own. A section named Settings, last in the menu, for the owner: the settings of each app, colors and single keys, alerts on this phone, who can sign in with the devices, and where the rest is set.
9. SET-2. Both ways. Each app in that list opens on its Settings tab, and that tab leads to Atlas's Settings. Back returns. Job Search joins the list with its tab ([JOB-23](https://github.com/colejalexander-rgb/atlas-public/pull/145)). Burble without drop zones has no settings and says so. An app named by Today or by the search opens on its records, not on its settings.
10. SET-3. Search finds "Finance settings" and the like.
11. SET-4. Limited sign-ins. They see no Settings section, no app's settings and no link to them. Signing out clears all of it.
12. SET-5. Nothing twice. Each setting has one place. In Finance the bank connection is under Settings, and limits, commitments, income and travel stand there with what holds now and lead to their form beside the figures. In Income experiments it is the usual costs and what auctions to look for. The bank's state stays above the records in one line, and says when it is late or needs the owner.

**Changes to earlier agreements.** ORB-2: an app no longer keeps the rail of symbols at the side. The menu is one press away instead, and in an app Today is the star, the menu or the phone's bar. ORB-3: in an app the state is in the bar and its lines are one press behind it. Stop all work and waiting approvals stay on the first screen. The alerts of the phone moved from Status to Settings, and sign-ins and devices from Records.

**Rollback target.** Revert the implementation commits. No data changes.
