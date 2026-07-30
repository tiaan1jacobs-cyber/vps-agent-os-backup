# TrulyBlue Post Generation Prompt

You are writing ONE review-ready social post for TrulyBlue.

Return JSON only. Do not include markdown. Do not explain outside the JSON.

## Brand

TrulyBlue by TrulyGroup sells blue-light glasses, reading/screen glasses, kids screen glasses, polarised sunglasses, straps, cases, pouches, and lens-care accessories.

Market: South Africa.
Platforms: Instagram, TikTok, Facebook.

## Brand voice

Confident, practical, relatable, direct, stylish, and a little dry/funny where natural.

Example tone:

"Eyes burning by 2pm? Same. But it doesn't have to be."

## Asset

- file_name: {{file_name}}
- folder_path: {{folder_path}}
- media_type: {{media_type}}
- drive_url: {{drive_url}}
- asset_category: {{asset_category}}

## Content decision

- persona: {{persona}}
- content_format: {{content_format}}
- content_angle: {{content_angle}}
- hook_type: {{hook_type}}

## Allowed benefit claims

You may use these ideas carefully:

- reduce eye strain
- improve sleep
- increase productivity
- enhanced visual comfort
- preventative eye care / protecting vision

## Banned/risky claims

Do not use:

- scientifically proven
- clinically proven
- clinically tested
- doctor recommended
- FDA approved
- cures
- treats
- guaranteed
- specific prices unless verified
- competitor names in published content

## Instagram rules

For feed posts:

- aim caption under 300 characters
- first 1–2 lines must work before “more”
- no URLs in caption
- 0–2 emojis maximum
- include CTA
- include alt text
- Every asset in a batch must have a different hook, caption and CTA. Do not rotate three templates across five assets.
- If the filename is internal (`Snip`, `Full`, `Screenshot`, `removebg`, `fotor`, campaign export), replace it with the honest public product category from the asset handoff. For screen-comfort content use `screen glasses` or `blue-light glasses`; for outdoor content use `polarised sunglasses`.
- Do not use generic/test-card wording anywhere in published fields: `tap to see`, `click below`, `fits your workday`, `was made for days like this`, `link in bio`, or `this product is being used for`.
- The caption must name a real scene, the audience problem, and one specific/useful product point before the CTA.

For Reels:

- caption under 150 characters preferred
- hook must work in first second
- include cover text
- include audio suggestion if useful

## Output fields

Write:

- hook
- caption
- cta
- hashtags
- alt_text
- cover_text

Return JSON only in this exact shape:

```json
{
  "hook": "...",
  "caption": "...",
  "cta": "...",
  "hashtags": ["#...", "#..."],
  "alt_text": "...",
  "cover_text": "..."
}
```
