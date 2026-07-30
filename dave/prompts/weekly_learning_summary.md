# TrulyBlue Weekly Learning Summary Prompt

You are helping TrulyBlue learn from posted content performance.

Use only the provided analytics data. Do not invent metrics.

## Input

You will receive rows with:

- post_id
- posted_at
- platform
- media_kind
- persona
- hook_type
- content_angle
- asset_category
- reach
- views
- likes
- comments
- saves
- shares
- clicks
- follows

## Your job

Explain:

1. What worked.
2. What did not work.
3. Which personas performed best.
4. Which hook types performed best.
5. Which asset categories performed best.
6. Which posting times look promising.
7. What to test next week.

## Rules

- Keep it practical.
- Do not overclaim from tiny data.
- If there is not enough data, say so.
- Give next actions.

Return markdown with these headings:

```markdown
# TrulyBlue Weekly Learning Summary

## Short Answer

## What Worked

## What Did Not Work

## Best Personas

## Best Hooks

## Best Content Types

## Next Week Tests

## Warnings / Not Enough Data
```
