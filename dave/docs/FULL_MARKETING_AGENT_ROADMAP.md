# TrulyBlue Full Marketing Agent Roadmap

This is the clear plan for building the full marketing agent Tiaan wants.

## Final goal

Tiaan should be able to say:

```text
Start the marketing agent.
```

Then the system should:

```text
1. Read TrulyBlue Google Drive.
2. Understand the products, photos, videos, docs, and brand rules.
3. Research competitors and content that is currently working.
4. Turn weak/raw content into stronger post ideas.
5. Create hooks, captions, CTAs, hashtags, alt text, scripts, cover text, and content angles.
6. Prepare images and videos for social formats.
7. Recommend mood, music direction, format, and posting time.
8. Build easy review/approval cards.
9. Only ask Tiaan for posting approval or big strategy choices.
10. Post approved content later.
11. Read analytics.
12. Learn what worked and adjust future content.
```

## Important correction

The system is not only a posting machine.

It must be a full marketing brain:

```text
researcher
strategist
writer
media preparer
scheduler
publisher
analytics learner
```

Posting is the end of the pipeline, not the start.

---

# Phase 1 — Brand and content understanding

## Purpose

Teach the system what TrulyBlue has and what it is allowed to say.

## Build pieces

```text
Drive scanner
asset index
brand/rules brain
product/category map
persona map
content quality scoring
```

## Output

```text
The system knows what assets exist and what they are useful for.
```

## Built so far

```text
Drive scan basics
asset classifier
content analyser
quality checker basics
```

## Still needed

```text
content quality scoring
strong/weak asset detection
brand voice profile
product/offers source of truth
```

---

# Phase 2 — Marketing research brain

## Purpose

Stop guessing. Learn what content is working in the market.

## Build pieces

```text
competitor list
competitor content scraper/research notes
trend collector
hook library
CTA library
format library
weekly research summary
```

## Research outputs

```text
what hooks are working
what formats are working
what pain points are common
what CTAs are common
what visual styles are common
what post times seem useful
what Reel styles are popular
what music/mood directions fit
```

## Example output

```text
Parents respond to simple screen-time hooks.
Short Reels with before/after visual comfort angles are useful.
Lifestyle sunglasses content should feel premium and visual.
Accessory posts should be practical and quick.
```

## Not built yet

This should be the next major brain section after the current safe skeleton.

---

# Phase 3 — Content strategy engine

## Purpose

Choose what to make before writing anything.

## Build pieces

```text
content pillars
campaign planner
asset-to-idea matcher
post type chooser
viral angle scorer
content calendar draft
```

## Content pillars example

```text
screen comfort
kids and screen time
sleep routine
outdoor glare/sunglasses
style/lifestyle
accessories/care
education/myth-busting
customer trust
```

## Output

```text
A weekly plan: which posts to make, why, and which assets to use.
```

---

# Phase 4 — Better AI writing

## Purpose

Turn raw content and research into strong marketing copy.

## Build pieces

```text
real AI writer call
hook generator
caption generator
CTA generator
hashtag generator
alt text generator
cover text generator
variation generator
brand voice checker
```

## Output

```text
3 to 5 strong variations per post idea.
```

## Rules

AI can write, but Python must check safety.

Banned claims stay blocked:

```text
clinically proven
scientifically proven
doctor recommended
FDA approved
cures
treats
guaranteed
```

---

# Phase 5 — Media enhancement

## Purpose

Make weak raw content more usable.

## Build pieces

```text
image resizing
cover text overlay
basic design templates
video trim/crop
Reel export
subtitle/transcription
thumbnail/cover picker
mood/music recommendation
```

## Output

```text
ready-to-review images and videos.
```

## Built so far

```text
image download from Drive
feed/story/square/cover image export
```

## Still needed

```text
video/Reel preparation
caption subtitles
music/mood recommendation
better visual templates
```

---

# Phase 6 — Review and approval UI

## Purpose

Make it easy for Tiaan to see what the robot is doing.

## Build pieces

```text
local dashboard
post cards
approve/reject buttons
feedback box
calendar view
status view
```

## Output

Tiaan sees:

```text
asset image/video
caption
hook
CTA
hashtags
reasoning
quality score
research reason
posting time suggestion
Approve / Reject / Change buttons
```

## Important

This is where Tiaan should be involved.

The system should not ask Tiaan to read raw files or technical logs.

It should only ask for:

```text
approval
feedback
big strategy decisions
account access
```

---

# Phase 7 — Scheduler and posting

## Purpose

Post approved content only.

## Build pieces

```text
posting queue
schedule rules
Composio or Meta API connector
posting logs
failure recovery
```

## Rule

Only this path may post:

```text
quality passed
reviewed
approved
scheduled
dry-run checked
posted
```

---

# Phase 8 — Analytics and learning

## Purpose

Let the system improve by results.

## Build pieces

```text
analytics collector
post performance database
hook score
CTA score
format score
time score
asset category score
weekly learning report
future recommendation update
```

## Metrics

```text
reach
views
likes
comments
saves
shares
profile visits
follows
clicks
watch time
```

## Output

```text
This week, parent screen-time posts got more saves.
Sunglasses Reels got more reach.
Accessory Stories were weak.
Try more parent empathy hooks next week.
```

---

# Phase 9 — Automation/managed agents

## Purpose

Make the system run with less manual work.

## Build pieces

```text
daily Drive scanner
weekly researcher
daily content planner
post builder
media preparer
approval notifier
scheduler
analytics learner
```

## Final automation loop

```text
Every morning:
- scan Drive
- check research notes
- choose best content opportunities
- build draft posts
- prepare media
- create approval cards

After approval:
- schedule
- post
- log result

Every week:
- collect analytics
- learn
- adjust next week
```

---

# What Tiaan's first step is

Tiaan's first step is not coding.

Tiaan's first step is to help define the marketing direction in simple choices:

```text
1. Which competitors should we watch?
2. Which products matter most first?
3. What tone should TrulyBlue sound like?
4. How much risk is allowed?
5. Which platform matters first: Instagram, Facebook, TikTok, or all?
```

If Tiaan does not know yet, Hermes should start with sensible defaults and create a starter competitor/product/persona list from Drive and public research.

---

# Hermes' next build order from here

## Next build 1 — Marketing research brain

Build:

```text
trulyblue_os/research.py
tests/test_research.py
scripts/run_research_brief.py
```

It should produce:

```text
research_brief.json
research_brief.md
hook_patterns
content_opportunities
competitor_notes
```

## Next build 2 — Content opportunity scorer

Build:

```text
trulyblue_os/opportunities.py
tests/test_opportunities.py
```

It should score assets by:

```text
asset quality
persona fit
research fit
content pillar
freshness
platform fit
```

## Next build 3 — Stronger AI writer

Build:

```text
AI-generated variations
3 hooks
3 captions
3 CTAs
hashtags
cover text
```

## Next build 4 — Review dashboard

Build:

```text
local visual UI
approval buttons
status board
```

---

# Simple truth

The system must not only post content.

It must become:

```text
TrulyBlue's automated marketing team.
```

Hermes builds and runs it.
Tiaan approves strategy and final posting.
Python checks and prepares.
AI writes and researches.
Analytics teaches the next loop.
