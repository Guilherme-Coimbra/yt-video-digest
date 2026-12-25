# Extraction evaluation

## 2026-12-08, video `O_zcc6Xl12g` (Lauren Tan, 17.5 min)

Reference: 12 slide screenshots taken by the repository owner. Anything not on those slides is unverified,
including timestamps and spoken claims.

Runs: first prompt on `gemini-3.6-flash` and `gemini-3.5-flash-lite`; second prompt (asks for exact chart
values, all diagram layers, and `[talk]` / `[inferred]` labels) on both.

### Correct

- Main argument, five-layer trust pyramid (3.6 only in the first round), feature map, outer-loop triggers.
- Large single figures such as comments going from 65,824 to 1,227 (second prompt).

### Wrong

| Slide | Model output (3.6 Flash unless noted) |
|---|---|
| 3,127 PRs in Oct, 10,732 total, Mar to Oct | 3,124 / 10,922 and 3,129 / 10,932; wrong start month and span |
| Releases 7, 19, 15 | 9, 19, 15 and 9, 14, 15 |
| Contributors 1 / 22 / 77 / 78 / 49 | Different in every run |
| Long chat, cold: 153 to 165 ms (8% worse) | 468 to 165 ms (65% better) |
| Window resize: 3.0 to 6.9 ms (130% worse) | "Reduced by 38%" |
| Idle memory +12%, idle CPU +100% | "Lower idle CPU and memory consumption" |

Other problems: the first prompt missed the performance table completely. `[talk]` was put on statements that
look like the model's own reasoning (clearest in Flash-Lite). Flash-Lite returned an empty stream several
times with the second prompt.

### Resolution

Asking for high media resolution, globally (`v1beta`) or per video part (`v1alpha`), left the input token
count unchanged (96,003 for the full video, 11,861 for a 130 s clip). In these tests there was no sign that the
setting applies to YouTube URLs. When asked to transcribe slides and write `[unreadable]` where needed, the
model produced invented values instead.

Not tested: the `agentic` video processing mode.

### Third prompt: content only

Owner's decision: record what the video says and shows, with no model analysis. Study notes were removed.
Rules: numbers only if spoken or in a slide title; no chart or table values; charts listed as
"Slides to open" with timestamps; trade-offs and lessons only as the speaker presents them.

`gemini-3.6-flash` against the screenshots:

- No invented chart values or reversed trends found.
- Five pyramid layers and the outer-loop triggers match. Listed slide titles match the screenshots shown.
- Missing: the outer-loop slide in "Slides to open"; the three parts of the feature map.
- Distorted: the Electron remark keeps "there is a ceiling" and drops "but electron apps can be decently fast".
- 227 contributors is correct but may come from a chart rather than speech.
- Unverified: 300 PRs a day, 6 months, 183 timers, 99% of comments, 70% of token spend, 11k PRs, timestamps.

`gemini-3.5-flash-lite`: usable as a backup, with thinner mechanisms, weaker trade-offs and one empty response.

Status: approved by the owner on 2026-12-08. One video only.

## Built pipeline, same video

Three real extractions with `gemini-3.6-flash` through the final code, with STE writing rules added.

- The owner approved the content-only version before the build.
- STE rules first made trade-offs that the talk did not state, and slide descriptions in place of titles.
  The prompt was corrected, and later runs used the slide titles.
- Detail varies between runs. The last run did not name all five pyramid layers, the three feature map
  parts or the outer-loop triggers, although the prompt asks for every item.
- The last run had two sentences that start with an `-ing` word. The automatic check reported both.
- One run quoted two chart values (65,824 and 1,227) despite the rule. Both were correct.

## 2026-12-25, ai.engineer as the source, same video

Compared the slide text on ai.engineer with the owner's screenshots. No notes were made in this check.

- Correct: 3,127 PRs in October, 10,732 total, March to October; contributors 1 / 22 / 77 / 78 / 49; long chat,
  cold 153 to 165 ms (8% worse); window resize 3.0 to 6.9 ms (130% worse); idle memory +12%, idle CPU +100%.
- Not found in the slide text: the releases figures (7, 19, 15).

The rule against chart values stays.

## 2026-12-25, notes from ai.engineer transcripts

Compared four notes with their transcripts. This was a check of selected claims, not of every line.

| Talk | Model | Result |
|---|---|---|
| `-ZQHi-OiED0` | 3.6 Flash | Good. "10 containers" came from a caption by the site. One cost was not in the talk. One "but" part was lost. |
| `bQp756z71R0` | 3.6 Flash | Good. "66 pull requests" is wrong: the speaker says sixty-six thousand. |
| `UexsaUJzmjg` | 3.6 Flash | Good. All checked numbers are in the talk. |
| `G5HSZdJKzCQ` | 3.5 Flash-Lite | Too thin for a 46-minute talk. Used because 3.6 Flash was overloaded. |

Changes: the comments of the site are removed from the slides, the prompt asks for numbers in full, and an
overloaded main model no longer leads to a backup note.

Later the same day, the daily quota of 3.6 Flash ran out and 3.5 Flash-Lite made a new note for `bQp756z71R0`.
The number 66,000 was correct, but the note was thinner and had a doubtful number: 43,000 scout runs, when a slide
says about 439,000. Owner's decision: no backup model.
