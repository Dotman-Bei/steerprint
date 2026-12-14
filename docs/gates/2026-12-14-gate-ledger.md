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
| 0 | Personal details: author name, team name, location, member details, interest in publishing | C | closing | chat | User supplies them; none are stored in the repo | none | done 08:17 (given in chat; not stored here) |
| 1 | Report in Apart's template: copy the template (private), fill it from `report/build/report.md` + `results/figures/`, add the evasion sentence to the abstract (<=250 words), check every reference link and remove what can't be confirmed (never fetch collusion.wiki), change no number, keep the AI label-audit wording | A | closing | claude-in-chrome (Google Docs in the user's signed-in Chrome) | User reads and edits the doc before export | doc stays private in the user's Drive; a wrong number is the main risk, so diff the numbers against report.md before export | done 09:09 (user said export) |
| 2 | PDF export to `report/final/steerprint-report.pdf`, `uv run steerprint check-final`, commit only that file and push | A | closing | claude-in-chrome (File > Download > PDF), Bash, git | none (download pre-authorized by the user) | private repo; one file committed | done 09:12 (commit 9dd6323) |
| 3 | Drive: upload `dist/upload` (7 files, each under 10 MB; replaces `dist/drive` per the user) into a new folder "Steerprint" | A (user authorised) | closing | claude-in-chrome to open drive.google.com and check the result | none | upload stays private until gate 4 | done 08:37 |
| 4 | Drive sharing: "anyone with the link can view" | A | closing | claude-in-chrome (Share dialog) | User's explicit yes first | makes the bundle (pseudonymised release, code zip, card) link-readable; the verification packet is not in the bundle | done 09:02 (user's yes) |
| 5 | Form fill from `docs/gates/submission-draft.md`, every TBD resolved from `results/`; Tracks 1 + 3 + dataset bounty; image = Figure 1 (two agents); attach the card, never the verification packet | A | closing | claude-in-chrome; check the signed-in Apart identity before filling | User reviews every field | filling only; nothing is submitted | done 09:16 (filled, not submitted) |
| 6 | Form submit | C | closing | claude-in-chrome | **User says "submit"** | irreversible first version; updates go through the private link | done 10:08 (user said submit) |
| 7 | Confidential email to sprints@apartresearch.com, subject starting "CONFIDENTIAL", attaching `data/private/verification_packet.md` | A | closing | Gmail connector: draft first, then send | **User says "send"** after reading the draft | sends private case URLs to the organisers only; the recipient comes from the user's instruction and the sprint page | done 09:00 (user said send) |

Recommended order: 0 then 1 then 2 (report first: it is the slowest step and the form needs the PDF); 3 runs
while you read the doc; 7 can go any time; 4, 5 and 6 last. Target first submission by about 10:30 WAT.

## Outcomes

(appended as gates run)

- 08:22 gate 7 (draft only): Gmail draft created, To sprints@apartresearch.com, subject "CONFIDENTIAL: Steerprint verification packet (Rogue AI: Early Warning & Attribution Hackathon)", attachment `verification_packet.md` (sha256 5278599c...). Not sent: waiting for "send".
- 08:33 gate 1: template copied to the user's Drive (private): https://docs.google.com/document/d/1Zb35CSl4NMGTXYallYVmVtxLXvq5TJ3TDIGlNnQUxvI/edit
  Body pasted from report.md; title, author, abstract filled; guidance and info box removed; footnote kept.
  References: kept 5 (sprint page; arXiv 2611.15522, 2611.06866, 2602.09185, 2604.27202, each with title and authors read from its abs page);
  removed 4 with no link (collusion.wiki, never fetched; Transluce; swarmcha.se; Google sweep) and their citations.
  Number check from the doc's own text export: 240/240 number tokens match report.md (+0.11 from the user's abstract sentence). Abstract 246 words.
  Waiting for the user's read and edit before export.
- 08:37 gate 3: Drive folder "Steerprint" https://drive.google.com/drive/folders/1Iy_JXvDEbo_ZAUuuIO03EHgAuACySH4l holds 7 files
  (data-venue-events.zip 9.5 MB, data-episodes.zip 6.8 MB, data-actions-and-tables.zip 1.2 MB, steerprint-code.zip 827 KB,
  steerprint-card.pdf 60 KB, README.md 10 KB, HOW-TO-RUN.txt 297 B), sizes checked in Drive. Zips checked first: no data/private, raw, key or salt files.
  Private until gate 4.
- 08:40 form read (nothing filled): fields are title, summary, PDF, publishing, Tracks 1/2/3 checkboxes, recording URL, code URL,
  slides file, image file, additional material URL, team name, location, member name/email/Discord/Scholar.
  No Redberry option (Redberry sponsors Track 3's 1st prize) and no dataset-bounty field.
- 08:51 gate 3 amendment (user's instruction): the old steerprint-code.zip (827 KB, held internal planning notes and a local path)
  moved to Drive's bin (that one file only, user-authorised); rebuilt dist/upload/steerprint-code.zip (818,428 B,
  sha256 370135d4...) uploaded in its place. Checked before upload: no brief, runsheet, gates, ops plan or .claude/;
  no local paths or personal identifiers. It still holds docs/superpowers/{manifest.json, plans (analysis, collector,
  deliverables, release), specs/steerprint-design.md}. Folder holds 7 files. `steerprint bundle` not run; dist/upload not rebuilt.
- 08:58 gate 1 edits at the user's request: header author table cut to one column (the empty author slots removed; affiliation on one line).
  Title changed (user's choice) to "Steerprint: Telling Unattended AI Agents from Human-Triggered Ones by Public Timing"; footnote kept.
  The card PDF and README in Drive keep the old title (no rebuild, per the user). New Gmail draft with the new title, same attachment;
  the first draft is still in Drafts, unsent.
- 09:00 gate 7: sent (user: "Send the verification email") the second draft (new title) to sprints@apartresearch.com,
  subject "CONFIDENTIAL: Steerprint verification packet (Rogue AI: Early Warning & Attribution Hackathon)", attachment
  verification_packet.md; confirmed in Sent (Gmail message 1a27391323ed71b0). The first draft (old title) is still in Drafts, unsent.
- 09:02 gate 4: Steerprint folder set to "Anyone with the link: Viewer" (user's yes). Checked logged out with curl: folder and
  card both return 200 with their titles. Card link for the form: https://drive.google.com/file/d/1n3ZtlJf9IyiR8ZyxcPSCZqUDp2hPplQB/view
- 09:10 gate 1 (user's request): restored two references, opened at the user's URLs (collusion.wiki not fetched):
  [6] Cable, Chiu, Pernice, Zhang, Anthony, Bas, Shen, Stosz, Steinhardt (Transluce, 23 Sep 2026), "Early rogue AI agent activity
  and attempts to hack found on urlquery.net", https://transluce.org/agent-activity
  [7] Eicher, Elasky, Howard-Jones, ConcurrentSquared, Frank, Perez, Shahjahan (swarmcha.se, 14 Oct 2026), "We found a Tencent
  agent fleet", https://swarmcha.se/posts/chinese-agent-fleet-full-report
  Related Work sentence reworded to what the pages support (Transluce links activity to a swarm previously attributed to OpenAI,
  partly by timing relative to the wiki activity; swarmcha.se traces a fleet to a Tencent Cloud sandbox, and the agents' calendars
  suggest an East Asian timezone). Number check rerun: no result number changed. Export still waiting for "export".
- Form decisions (user): no dataset-bounty line; Discord and Google Scholar blank; Additional material = the card's Drive link;
  docs/superpowers stays in the code zip.
- 09:09 gate 1 final edits (user's request): E1 delay table widened (label column 3.2 cm, eight value columns 1.5 cm) so every
  number sits on one line and the table stays on one page; values unchanged (checked against report.md). Appendix A, Dual use:
  "tells an operator how much delay hides a schedule" -> "shows an operator what it takes to hide a schedule".
- 09:12 gate 2: PDF exported (user said "export") to report/final/steerprint-report.pdf (318,411 B, 9 pages, sha256 56203e3f103a914e...),
  committed alone as 9dd6323 and pushed. PDF title: "Steerprint: Telling Unattended AI Agents from Human-Triggered Ones by Public Timing".
  `uv run steerprint check-final` FAILS with one problem only: "abstract has 259 words (needs 150-250)". Cause: the checker reads from
  the Abstract heading to the Introduction heading, and the title footnote ("1 Research conducted at the Rogue AI: Early Warning &
  Attribution Hackathon, December 2026", 13 words) falls in between at the foot of page 1. The abstract itself is 246 words. With only
  that footnote line removed, every final check passes. The user accepted this (option 1); the checker was not changed.
- 09:16 gate 5: form filled in the user's Chrome, NOT submitted. The site has no sign-in; the form identifies the team by the member
  email, which matches the sprint registration. Fields read back from the page: title = the PDF's exact title; summary = the report
  abstract (246 words); PDF = report/final/steerprint-report.pdf; publishing = Yes; Tracks 1 and 3; recording, slides, Discord,
  Scholar blank; code = Drive folder link; image = results/figures/fig1_timeline.png; additional material = card Drive link
  (never the verification packet); team Steerprint; location Ibadan, Nigeria; member 1 name and email as the user gave them.
  Waiting for the user's "submit".
- 10:08 gate 6: submitted (user: "submit"; Discord left as "heisbei_" on the user's answer "Keep it, then submit"). A first click
  hit the terms line after the dialog's layout shifted and sent nothing (dialog still open, no request, no error, no email), so the
  button was pressed once more; the page showed "Uploading PDF report... 100%", then "Project submitted"
  (apartresearch.com/success-submission?sprint=agent-attribution-2026). Apart's confirmation email arrived 10:08:46 WAT
  (subject: the exact title + "successfully submitted"); it holds no private link. Per the success page the private link comes
  in a separate email, "usually within minutes and at most a few hours"; inbox and spam checked at 10:10: not there yet.
  Updates before the deadline: resubmit with the exact same title and every field filled, through the newest email's link.
- Gate 7 rechecked: the verification email is in Sent with its attachment (message 1a27391323ed71b0); no resend needed.
- Success page note: "Do not publish your project or its code anywhere until the infohazard review is finished." The Drive
  folder is set to anyone-with-the-link (needed so judges can open the code link); it is not published or listed anywhere.
- 11:16 gate 6 update (user: "submit"): through the newest private link (sprints@apartresearch.com, 10:14 WAT) the portal opened
  already signed in on this browser (a sign-in code had been requested at 10:17 WAT; I did not enter any code). The portal edits in
  place ("Save changes"), not a fresh form. Added Presentation recording = Drive file steerprint-demo.mp4 (opens logged out, 200);
  every other field unchanged and read back first (same title, 246-word abstract, PDF kept, Tracks 1 + 3, code folder, card link,
  team, location, member, Discord). The portal edit form has no image or Google Scholar field. Saved once: page said "Saved. Your
  whole team has been emailed."; the submission page now lists a Presentation recording link; Apart's "Your submission was
  changed" email arrived 11:16:13 WAT. Status: Under review.
