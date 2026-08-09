---
name: full-market-research-workflow
description: Use this comprehensive market research workflow skill when the agent must plan evidence collection, retrieve source-backed facts, normalize competitor records, compose a stable comparison table, run quality checks, and produce a cited market research deliverable.
---

# full-market-research-workflow

Skill specification: https://agentskills.io/specification

Editing notes:

- `SKILL.md` is required by the Agent Skills specification.
- `name` and `description` in frontmatter are required.
- `name` must match the parent folder name and use lowercase letters, numbers, and hyphens.
- Keep runtime instructions in this file concise; move detailed schemas, examples, templates, and scripts into sibling folders.
- This folder intentionally demonstrates a complete skill layout: `agents/`, `references/`, `scripts/`, `templates/`, and `assets/`.

## When To Use

Use this skill for end-to-end competitive market research tasks where the output must be traceable, source-backed, and formatted for review.

Do not use this skill for investment advice, legal conclusions, procurement recommendations, or unsupported claims about pricing or availability.

## Workflow

1. Clarify the research goal, target industry, competitors, expected output format, and required dimensions.
2. Create a compact evidence plan before calling search or fetch tools.
3. Prefer official sources: pricing pages, product pages, docs, release notes, and public repositories.
4. Normalize each competitor into comparable fields before composing prose.
5. Record source URL, access date, fact category, and confidence for every material claim.
6. Compose a stable Markdown comparison table.
7. Write an evidence log separate from the table.
8. Run report quality checks before finalizing.
9. Mark stale, missing, or uncertain facts instead of inventing them.

## Required Outputs

- `comparison-table.md`: stable Markdown table with one row per competitor.
- `evidence-log.md`: source list with access dates and fact categories.
- `metadata.json`: input summary, source summary, tool summary, and generation timestamp.
- `summary.txt`: short demo-friendly narrative summary.

## Quality Rules

- Keep competitor order aligned with user input when known.
- Keep table columns stable unless the user explicitly requests different columns.
- Do not mix multiple competitors into a single row.
- Do not put long citations in every table cell; keep detailed citations in the evidence log.
- Use `manual verification needed` for unclear pricing, availability, or product positioning.

## Optional Resources

- Read `references/evidence-schema.md` when you need the normalized fact schema.
- Read `references/source-quality.md` when deciding whether a source is reliable enough.
- Use `templates/comparison-table.md` when composing the final table.
- Use `scripts/normalize_research_items.py` for deterministic normalization examples.
- Assets in `assets/` are placeholders for UI/editor previews and should not be loaded unless needed.
