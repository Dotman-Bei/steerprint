# Gate ledger: Steerprint closing pass (2026-12-14)

Seat: gate-concierge, closing pass, model `claude-opus-5-5`, tier top, effort high.
Hard close: 2026-12-14 12:59 WAT (Dec 13 23:59 AoE), no late submissions. Ledger opened 08:15 WAT.

## Tollgate (this session)

| Row | Check | Result |
|---|---|---|
| 5 | claude-in-chrome responds | PASS: tab context read, sprint page loaded |
| 6 | computer-use | not granted, and no gate needs it |
| 7 | inbox reachable | PASS: Gmail connector searched the inbox (the account the sprint emails go to) |
| 15 | env store | n/a: no secrets in this pass |
| - | Google Drive connector | NOT authorized: Drive folder upload falls to the user (gate 3) |
| - | repo | private `Dotman-Bei/steerprint`, clean at `ab387b0`; stays private, no flip, no deploy (user's instruction) |

Sprint page check: the "official template" link is
`docs.google.com/document/d/19mzyTP0A9yEOAH-Z9jx2OLNy4zy-nVOB_XMEcUEtkQg/copy`, the same link as
ops plan Task 8. Redberry sponsors Track 3's 1st prize ("Best attribution classifier under evasion");
there is no separate Redberry entry on the sprint page. Check the form for an option.

## Gates

| # | Gate | Tier | Pass | Tool plan | Human moment | Risk note | Status |
|---|---|---|---|---|---|---|---|
| 0 | Personal details: author name, team name, location, member details, interest in publishing | C | closing | chat | User supplies them; none are stored in the repo | none | pending |
| 1 | Report in Apart's template: copy the template (private), fill it from `report/build/report.md` + `results/figures/`, add the evasion sentence to the abstract (<=250 words), check every reference link and remove what can't be confirmed (never fetch collusion.wiki), change no number, keep the AI label-audit wording | A | closing | claude-in-chrome (Google Docs in the user's signed-in Chrome) | User reads and edits the doc before export | doc stays private in the user's Drive; a wrong number is the main risk, so diff the numbers against report.md before export | pending |
| 2 | PDF export to `report/final/steerprint-report.pdf`, `uv run steerprint check-final`, commit only that file and push | A | closing | claude-in-chrome (File > Download > PDF), Bash, git | none (download pre-authorized by the user) | private repo; one file committed | pending (after 1) |
| 3 | Drive: upload `dist/drive` (240 MB, 239 MB of it `data/`) as one folder | B | closing | claude-in-chrome to open drive.google.com and check the result | **User drags `dist/drive` into Drive**: the Drive connector isn't authorized and the browser upload tool caps at 10 MB a call | upload stays private until gate 4 | pending |
| 4 | Drive sharing: "anyone with the link can view" | A | closing | claude-in-chrome (Share dialog) | User's explicit yes first | makes the bundle (pseudonymised release, code zip, card) link-readable; the verification packet is not in the bundle | pending (ask first) |
| 5 | Form fill from `docs/gates/submission-draft.md`, every TBD resolved from `results/`; Tracks 1 + 3 + dataset bounty; image = Figure 1 (two agents); attach the card, never the verification packet | A | closing | claude-in-chrome; check the signed-in Apart identity before filling | User reviews every field | filling only; nothing is submitted | pending (after 1-4) |
| 6 | Form submit | C | closing | claude-in-chrome | **User says "submit"** | irreversible first version; updates go through the private link | pending |
| 7 | Confidential email to sprints@apartresearch.com, subject starting "CONFIDENTIAL", attaching `data/private/verification_packet.md` | A | closing | Gmail connector: draft first, then send | **User says "send"** after reading the draft | sends private case URLs to the organisers only; the recipient comes from the user's instruction and the sprint page | pending |

Recommended order: 0 then 1 then 2 (report first: it is the slowest step and the form needs the PDF); 3 runs
while you read the doc; 7 can go any time; 4, 5 and 6 last. Target first submission by about 10:30 WAT.

## Outcomes

(appended as gates run)
