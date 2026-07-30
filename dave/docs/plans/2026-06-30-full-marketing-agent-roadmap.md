# TrulyBlue Full Marketing Agent Roadmap

> **For Hermes:** Use `test-driven-development` for code tasks and keep posting disabled until the approval gate is built and explicitly enabled.

**Goal:** Build a local-first autonomous marketing system for TrulyGroup / TrulyBlue that can read Drive, understand assets, research content opportunities, make posts/Reels/Stories, request approval, later publish, collect analytics, and improve over time.

**Architecture:** Google Drive is the content cupboard. The local project is the brain: Python scans, indexes, checks, edits, and stores decisions in SQLite. Hermes orchestrates scheduled runs and AI writing/research. Posting stays off until approval and safety gates exist.

**Tech Stack:** Hermes, Python, SQLite, Google Drive API, Pillow, FFmpeg, optional Whisper/faster-whisper, Meta Graph API later, local scheduled jobs first.

---

## Phase 0 — Foundation Already Started

**Status:** In progress / partly complete.

**Done now:**
- Google Drive OAuth connected.
- Local project created at `/Users/Topg/Documents/trulyblue-marketing-os`.
- Drive folders confirmed:
  - TrulyBlue: `1rQWJGtAh_4HbYXmfpd1GMl5VWrnJ4yaj`
  - FBI Trulyblue: `1nMFco9orZxYrRJ-pwJluZUVUnnP4ror4`
- Drive scanner built.
- SQLite asset index built.
- Tests pass: `4 passed`.

**Current real scan result:**
- FBI Trulyblue: 624 items, 596 postable media assets, 589 images, 7 videos.
- TrulyBlue organized folder: 337 items, 153 postable images.

**Verification command:**

```bash
cd /Users/Topg/Documents/trulyblue-marketing-os
PYTHONPATH=/Users/Topg/Documents/trulyblue-marketing-os /opt/anaconda3/bin/pytest tests -q
```

Expected:

```text
4 passed
```

---

## Phase 1 — Content Library Brain

**Purpose:** Make the system properly understand what content exists before it writes anything.

**What it will do:**
1. Read Google Drive metadata.
2. Classify each file as image, video, brand doc, research doc, draft, or reference.
3. Classify media into personas and categories.
4. Store it in SQLite.
5. Track whether content was used before.
6. Avoid using the same asset too often.

**Files:**
- `trulyblue_os/assets.py`
- `trulyblue_os/drive_scan.py`
- `trulyblue_os/db.py`
- `scripts/scan_drive.py`
- `tests/test_drive_index.py`
- `tests/test_db.py`

**Done when:**
- The system can answer: “What usable content do we have?”
- It can show image/video counts by product/category/persona.
- It can mark assets as used/not used.

**Safety:**
- Read-only Drive access for scanning.
- No deleting or moving client files.

---

## Phase 2 — Brand + Rules Brain

**Purpose:** Make the system understand TrulyBlue’s voice, rules, audience, claims, hooks, CTAs, and Instagram rules.

**What it will do:**
1. Read brand/control files from Drive.
2. Save stable brand rules locally.
3. Store banned claims and allowed claims.
4. Store personas and hook types.
5. Store Instagram/Reels rules.

**Files to create/modify:**
- `trulyblue_os/brand_rules.py`
- `trulyblue_os/quality.py`
- `data/brand_rules.json`
- `tests/test_brand_rules.py`
- `tests/test_quality.py`

**Done when:**
- The system can reject risky text like “clinically proven” or “guaranteed”.
- It can explain why a caption passes/fails.
- It can keep captions within Instagram/Reels length rules.

**Safety:**
- AI is not trusted blindly.
- Python checks claims, links, caption length, hashtags, CTA, banned terms.

---

## Phase 3 — Controlled AI Writing Layer

**Purpose:** Let AI write better posts, but inside strict rules.

**What it will do:**
1. Pick one asset.
2. Pick one persona.
3. Pick one hook type.
4. Build a small prompt.
5. Ask AI for strict JSON only.
6. Parse JSON safely.
7. Run quality checks.
8. Fall back to safe templates if AI fails.

**Required JSON:**

```json
{
  "hook": "...",
  "caption": "...",
  "cta": "...",
  "hashtags": ["#..."],
  "alt_text": "...",
  "cover_text": "..."
}
```

**Files to create/modify:**
- `prompts/post_generation.md`
- `trulyblue_os/ai_writer.py`
- `trulyblue_os/generator.py`
- `tests/test_ai_writer.py`
- `tests/test_generator.py`

**Done when:**
- It can generate 10 safe review-ready captions.
- If AI gives broken output, the system still works using fallback templates.
- Every generated post has hook, caption, CTA, hashtags, alt text, cover text.

**Safety:**
- Small prompts only.
- Never send the whole Drive to AI.
- Never trust AI output until quality checker passes it.

---

## Phase 4 — Research Brain

**Purpose:** Understand what content is likely to work before generating posts.

**What it will research:**
1. Competitor content styles.
2. Reels hooks in eyewear, blue-light glasses, sunglasses, screen comfort.
3. Instagram/TikTok content patterns.
4. CTA patterns.
5. Posting-time patterns.
6. Seasonal ideas for South Africa.

**Important:** Research should become reusable rules, not random advice.

**Files to create/modify:**
- `trulyblue_os/research.py`
- `data/research_insights.json`
- `reports/research_summary.md`
- `tests/test_research.py`

**Done when:**
- It can produce a weekly research summary.
- It can turn research into content ideas.
- It can score ideas by likely usefulness.

**Safety:**
- Research informs drafts, but does not auto-post.
- No competitor names in published captions unless manually approved.

---

## Phase 5 — Review-Ready Post Packs

**Purpose:** Create folders you can inspect and approve.

**What each post pack includes:**
- `post.json`
- `caption.txt`
- `hashtags.txt`
- `asset_link.txt`
- `reasoning.txt`
- `quality_report.json`
- later: prepared image/video files

**Files to create/modify:**
- `scripts/generate_review_batch.py`
- `trulyblue_os/review_pack.py`
- `tests/test_review_pack.py`

**Done when:**
- One command creates a batch of draft posts.
- Drafts are saved locally in `posts/review/...`.
- Each draft explains why the asset/persona/hook was chosen.

**Safety:**
- Review-only.
- No posting.

---

## Phase 6 — Image Preparation

**Purpose:** Make images ready for Instagram formats.

**What it will do:**
1. Download selected Drive image.
2. Prepare 4:5 feed image.
3. Prepare 1:1 square image.
4. Prepare 9:16 Story/Reel cover image.
5. Optionally add cover/hook text.
6. Save edited outputs into the review pack.

**Tools:**
- Pillow

**Files to create/modify:**
- `trulyblue_os/media_image.py`
- `tests/test_media_image.py`

**Done when:**
- Each image post has correct Instagram-sized output files.
- Original files are not damaged or overwritten.

**Safety:**
- Work on local copies only.
- Never modify Drive originals.

---

## Phase 7 — Video/Reel Preparation

**Purpose:** Make video assets usable as Reels/Stories.

**What it will do:**
1. Download selected Drive video.
2. Inspect dimensions/duration.
3. Crop/resize to 9:16.
4. Trim weak starts if possible.
5. Extract cover frame.
6. Export final Reel file.

**Tools:**
- FFmpeg
- later OpenCV if needed

**Files to create/modify:**
- `trulyblue_os/media_video.py`
- `tests/test_media_video.py`

**Done when:**
- Existing videos can become Reel-ready files.
- Cover frame is generated.
- Video export is verified by FFmpeg/ffprobe.

**Safety:**
- Local copies only.
- No auto-posting.

---

## Phase 8 — Subtitles / Transcription

**Purpose:** Improve Reels with captions/subtitles.

**What it will do:**
1. Transcribe video speech if present.
2. Create `.srt` subtitles.
3. Optionally burn subtitles into Reel.
4. Save transcript for caption writing.

**Tools:**
- faster-whisper or whisper.cpp

**Files to create/modify:**
- `trulyblue_os/transcription.py`
- `tests/test_transcription.py`

**Done when:**
- Video speech can become text.
- Subtitles can be attached or burned in.

---

## Phase 9 — Approval Workflow

**Purpose:** This is the gate between safe drafts and future posting.

**Post states:**

```text
draft → review → approved → scheduled → posted → failed
```

**What it will do:**
1. Create review drafts.
2. Let Tiaan approve/reject/edit.
3. Only approved posts may be scheduled.
4. Rejected posts are stored with a reason.

**Files to create/modify:**
- `trulyblue_os/approval.py`
- `scripts/list_review_posts.py`
- `scripts/approve_post.py`
- `scripts/reject_post.py`
- `tests/test_approval.py`

**Done when:**
- Nothing can reach posting unless its state is `approved`.

**Safety:**
- This phase is mandatory before posting integration.

---

## Phase 10 — Scheduler

**Purpose:** Decide when approved posts should go out.

**What it will do:**
1. Pick posting slots.
2. Avoid posting too often.
3. Balance personas/hook types/categories.
4. Create a weekly calendar.
5. Store scheduled times in SQLite.

**Files to create/modify:**
- `trulyblue_os/scheduler.py`
- `scripts/build_content_calendar.py`
- `tests/test_scheduler.py`

**Done when:**
- It can create a weekly posting plan.
- It can say what will post and when.

**Safety:**
- Scheduling does not mean posting yet.

---

## Phase 11 — Dry-Run Publishing Payload

**Purpose:** Prepare for posting without actually posting.

**What it will do:**
1. Convert approved post into Meta/Instagram API payload.
2. Validate required fields.
3. Save payload locally.
4. Print what would be posted.

**Files to create/modify:**
- `trulyblue_os/publisher.py`
- `scripts/dry_run_publish.py`
- `tests/test_publisher.py`

**Done when:**
- The system can show exactly what it would post.
- No API post call is made yet.

**Safety:**
- Dry run only.

---

## Phase 12 — Real Posting Integration

**Purpose:** Post automatically only after the approval system is proven.

**Preferred route:**
- Meta Graph API, because it is official and cheapest long-term.

**Possible optional route:**
- Composio if it saves time and stays cheap/free.

**What it will do:**
1. Connect Instagram/Facebook business account.
2. Upload media.
3. Create post/reel container.
4. Publish approved scheduled content.
5. Store post ID and URL.
6. Mark failures clearly.

**Files to create/modify:**
- `trulyblue_os/meta_api.py`
- `scripts/publish_approved.py`
- `tests/test_meta_api.py`

**Done when:**
- A manually approved test post can be published successfully.

**Safety:**
- Must require `approved` state.
- Must support dry-run mode.
- Must never post drafts.
- Must log every publish attempt.

---

## Phase 13 — Analytics Collection

**Purpose:** Learn what happened after posting.

**What it will collect:**
- Reach
- Views
- Likes
- Comments
- Saves
- Shares if available
- Follows if available
- Clicks if available
- Posting time
- Media type
- Persona
- Hook type
- Asset category

**Files to create/modify:**
- `trulyblue_os/analytics.py`
- `scripts/collect_analytics.py`
- `tests/test_analytics.py`

**Done when:**
- Posted content gets performance data saved locally.

---

## Phase 14 — Learning Engine

**Purpose:** Make future posts better using real results.

**What it will do:**
1. Score personas.
2. Score hooks.
3. Score asset categories.
4. Score posting times.
5. Detect what performed badly.
6. Create weekly recommendations.
7. Feed those recommendations into the next batch.

**Files to create/modify:**
- `trulyblue_os/learning.py`
- `reports/weekly_summary.md`
- `tests/test_learning.py`

**Done when:**
- It can say: “This kind of post worked better, make more like this.”
- It can say: “This did badly, avoid or change it.”

---

## Phase 15 — Hermes Automation Jobs

**Purpose:** Let the system run with less human work.

**Local first:**
- Daily scan Drive.
- Weekly research update.
- Generate review batch.
- Collect analytics after posts.
- Produce weekly report.

**Later VPS:**
- Move jobs to a small always-on server if needed.

**Safety:**
- Local jobs first.
- Auto-post job only after approval workflow and real posting are tested.

---

# Operating Modes

## Mode 1 — Safe Build Mode

Current mode.

```text
Read Drive → index content → create drafts → no posting
```

## Mode 2 — Review Mode

Next practical mode.

```text
Read Drive → research → generate drafts → prepare media → Tiaan approves/rejects
```

## Mode 3 — Scheduled Approval Mode

After review mode works.

```text
Approved posts → content calendar → dry-run payloads
```

## Mode 4 — Controlled Auto-Posting Mode

Only later.

```text
Approved + scheduled posts → Meta API → post → log result
```

## Mode 5 — Self-Learning Mode

After posts have real analytics.

```text
Published posts → analytics → learning scores → better future posts
```

---

# Near-Term Build Order

1. Finish content library brain.
2. Add brand/rules brain.
3. Add controlled AI writing.
4. Generate first review-ready post batch.
5. Add image preparation.
6. Add video/Reel preparation.
7. Add approval states.
8. Add scheduler/dry-run publishing.
9. Only then add real posting.
10. Then add analytics and learning.

---

# Core Safety Rules

1. No auto-posting until approval workflow exists.
2. No Drive originals are modified.
3. No secrets printed in logs or summaries.
4. No risky claims like “clinically proven”, “guaranteed”, “cures”, or unverified prices.
5. AI writes words; Python checks rules.
6. AI does not scan the whole Drive every day.
7. Every major code feature gets tests first.
