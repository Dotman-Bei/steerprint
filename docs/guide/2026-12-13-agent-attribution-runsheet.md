# Runsheet: Rogue AI: Early Warning & Attribution Hackathon

## Event
- URL: https://apartresearch.com/sprints/agent-attribution-2026
- **Deadline: 2026-12-13 23:59 AoE = 2026-12-14 11:59 UTC = 2026-12-14 12:59 WAT.** Internal submit target: 2026-12-14 09:00 WAT.
- Judging: three dimensions scored 1-5, no weights published: Impact Potential & Innovation; Execution Quality; Presentation & Clarity. A safety-rule breach disqualifies.
- Teams of 1-5, solo allowed, online.

### Event facts every step needs (read from the page on 2026-12-13)
- Tracks: 1 Collect (find real agent activity, assess actor type; $2,000 / $1,000 / $500), 2 Simulate (sponsor White Circle; $1,250 / $750 / $500), 3 Attribute ($1,000 / $600 / $400; 1st is the Redberry evasion prize). Up to four $500 dataset bounties.
- Six actor types: rogue agent alone or steering agents; misaligned agent very loosely supervised by a benign operator; misaligned agent loosely supervised; agent loosely steered by a malicious human; agent closely steered by a malicious human; agent hijacked by third-party injected content.
- Submit: PDF report on Apart's template (max 8 pages excluding references and appendices, title + 150-250 word abstract, required appendix "Limitations and Dual-Use / Ethical Considerations"), code, data (tracks 1 and 2), one-page card. Video (3-5 min) optional. Code and data go in one Google Drive folder, view link in the form.
- Template: https://docs.google.com/document/d/19mzyTP0A9yEOAH-Z9jx2OLNy4zy-nVOB_XMEcUEtkQg/copy?usp=sharing
- Data schema: JSONL or CSV, one record per event: id, UTC timestamp, source, actor type (1-6), confidence 0-1. Track 1 adds stage (planning / acting / dormant) and evidence. Fields described in README.
- The canary line in README.md must also appear in every data file.
- Only the weekend's work is judged; pre-existing work must be marked. Made-up results or references can disqualify.
- Safety: stay passive in the wild; honeypots only observe; simulations stay sealed; ask before scanning; report live finds privately to sprints@apartresearch.com with URGENT in the subject; handle data with care.
- **Do not publish the project or the GitHub repo externally before the infohazard review finishes.** No public flip, no launch post.
- Prizes: paid by bank transfer from a US charity; 30% withholding for citizens of countries without a US tax treaty (https://apartresearch.com/sprints/prize-terms).

## Project repo
- **`Dotman-Bei/steerprint`** (private): renamed by idea-forge on 2026-12-13 from `Dotman-Bei/agent-attribution-2026`, which the guide created that day. GitHub redirects the old name. Every kickoff from now on uses `REPO: Dotman-Bei/steerprint`.
- Local clone: `C:\Users\bamig\Documents\VIBE CODE\Hackathons\agent-attribution-2026` (folder name kept on purpose; `origin` now points at `https://github.com/Dotman-Bei/steerprint.git`).
- Kit: `C:\Users\bamig\Documents\VIBE CODE\Hackathons\build-system`.

## Tollgate
- `docs/tollgate/2026-12-13-tollgate.md`: 0 CLEAR, 1 CLEAR, 2 CLEAR (stack rows pending), 3 CLEAR (session rows re-probed at boot).

## Goal
Win a prize; the user asked for "any of the sponsor's track".

## Skills
Solidity/DeFi, TypeScript/React, Python/ML.

## Strategy decisions
| Step | Decision | Reason |
|---|---|---|
| 0a extractor | skip | No sponsor SDK is required, and the facts are recorded above |
| 0 idea-forge | run, 75-minute box | No idea yet; the idea decides Impact & Innovation |
| 1 architect | run; no `## Frontend contract` | Deliverable is a report, not an app |
| 1.5 frontend-taste | skip | No UI. If one is ever added, seesaw.website is the only visual source |
| 2 orchestrator | run, autonomous, report reviewed by the user | Deadline |
| 2.5 demo-studio | skip | Video is optional |
| 3 gate-concierge | closing pass; preflight only if the brief needs a key | Drive upload and form |

- Tracks: **1 Collect (anchor)**: largest prize ladder, works on public data with no LLM budget, data is eligible for a $500 bounty. **3 Attribute** (second): $1,000 first prize sponsored by Redberry, needs labelled data. **2 Simulate** only with LLM API access, which this machine does not have.
- Risk appetite: **safe-feasible**. About one build day; differentiate with the data source, not build size.
- Sponsor depth: deep: none. Optional: Adaption credits. Skip: onBuzz, Anticells. White Circle / Redberry only if the track changes.
- Mode: guided.

## Talk notes (read by the guide 2026-12-13 from Zoom auto-transcripts: summaries and selected passages only)
- Logistics: no late submissions; the form stays open one extra hour; submit early and update through the private link emailed to the team. Report 4 to 8 pages (8 is the cap). Submissions may span tracks but should stay focused; at most two projects. Track 3 is judged on the approach, not accuracy. Abarian reviews the datasets and reruns experiments. Pseudonymise real people. Project pages stay hidden until the infohazard review ends.
- Redberry (evasion prize): judged on reasoning, data quality, validation, direction (worth pursuing beyond the weekend) and originality; a perfect solution is not expected. Timing and causality were named as key signals.
- Abarian: wants evidence and stated confidence, not a bare classifier score; using the UK probability yardstick wording is good practice.
- Not opened: the other talks.

## Guide review of the brief (2026-12-13)
- Complete and pushed. Calendar fit: yes, but tight.
- Risk for the architect: the steering label comes from the trigger author's role, so a 'role of the preceding human' feature nearly restates the label. The headline must be timing-only.
- Risk: scheduled vs human-triggered is likely easy from timing; operator vs third party may be near chance. Test early on a small sample.
- Tension: evidence per case vs hashed repo names. The architect decides how a judge verifies a case.

## Time plan (revised, WAT)
| By | Milestone |
|---|---|
| Sun 18:00 | Design approved |
| Sun 19:00 | Spec, plans, manifest committed |
| Sun 21:00 | Collector running; early operator-vs-third-party check |
| Mon 05:00 | Results frozen |
| Mon 07:00 | First version submitted |
| Mon 09:00 | Final version submitted |

## Step status
| Step | Status | Artifact | Seat |
|---|---|---|---|
| 0 | done 2026-12-13 ~16:15 WAT (about 7 h behind the time plan) | `docs/idea-forge/2026-12-13-steerprint-brief.md`: Steerprint, Tracks 1 + 3 + dataset bounty | claude-opus-5-5, max |
| 1 | done. Phase 1 ~17:35 WAT (spec, collector + ops plans, manifest v1, submission draft, stack rows). Phase 2 ~18:45 WAT: release, analysis and deliverables plans, ops Tasks 3-9, manifest v2 (43 tasks, validated). Every plan's code was run in scratch at its gate counts, and the four plan reviews were applied | `docs/superpowers/` | claude-opus-5-5, xhigh |
| 2 | done 2026-12-14. 43-task build and ops run; release frozen at 00:00Z; tier C; unattended vs human-triggered balanced accuracy 0.90 (0.87-0.92). AI label audit: 25 labels, 0 wrong, 2 unclear (24 checked by a Claude session, 1 by the author) | `results/`, `report/`, `data/release/` | |
| 3 | submitted 2026-12-14 10:08 WAT (Tracks 1 and 3); verification packet emailed 09:00. Pending: demo video, added by resubmitting | `docs/gates/2026-12-14-gate-ledger.md` | claude-opus-5-5 |

## Next action
Submitted. Optional demo video: add it through Apart's private update link before 12:59 WAT, resubmitting with exactly the same title and every field. Then restore the laptop's sleep settings. Do not publish the project or code until the infohazard review finishes; the Drive folder stays link-shared so judges can open it.

## Open blockers
- Apart's private update link had not arrived at 10:10 WAT (the page says minutes to hours).
