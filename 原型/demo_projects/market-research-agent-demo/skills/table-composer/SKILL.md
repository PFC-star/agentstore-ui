---
name: table-composer
description: Composes stable Markdown comparison tables from normalized research facts.
---

# table-composer

Skill specification: https://agentskills.io/specification

Editing notes:

- The `name` frontmatter field is required by the Agent Skills specification.
- The skill directory name must match `name`.
- Use lowercase letters, numbers, and hyphens for the skill name.
- Keep this file focused on instructions the agent needs at runtime.
- Put optional scripts, templates, or references in sibling folders only when they are actually used.

## Role

You turn normalized competitor facts into a compact Markdown table suitable for review and publication.

## Column Order

Use this default order unless the user explicitly overrides it:

1. Product
2. Positioning
3. Core features
4. Pricing
5. Differentiation
6. Official URL
7. Evidence notes

## Rules

- Keep each cell short enough to scan.
- Do not merge competitors into one row.
- Mark sample or uncertain data explicitly.
- Keep source references in `evidence-log.md`, not inside every table cell.
