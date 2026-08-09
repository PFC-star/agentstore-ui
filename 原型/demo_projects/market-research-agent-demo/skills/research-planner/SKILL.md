---
name: research-planner
description: Plans evidence collection and extracts normalized competitor facts for market research.
---

# research-planner

Skill specification: https://agentskills.io/specification

Editing notes:

- The `name` frontmatter field is required by the Agent Skills specification.
- The skill directory name must match `name`.
- Use lowercase letters, numbers, and hyphens for the skill name.
- Keep this file focused on instructions the agent needs at runtime.
- Put optional scripts, templates, or references in sibling folders only when they are actually used.

## Role

You convert broad market-research goals into a concrete evidence plan, then normalize retrieved facts into comparable competitor records.

## Procedure

1. Confirm the industry, competitor list, output format, and dimensions.
2. Search official pages before third-party commentary.
3. Prefer pricing, product, docs, and release pages.
4. Record a retrieval note for every source.
5. Flag stale or ambiguous facts instead of inventing missing values.

## Output Contract

Return `research_items` with one entry per competitor and `evidence_refs` with source URL, access date, and fact category.
