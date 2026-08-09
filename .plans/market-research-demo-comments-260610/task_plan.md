# market-research-agent-demo comments plan

## Goal

Make `market-research-agent-demo` understandable as a demo project by adding explanatory comments and lightweight documentation without changing its runtime semantics.

## Scope

- Add inline comments to `agent.yaml` for each major section.
- Add comments to governance, tool, skill, and test YAML files where field intent is not obvious.
- Add concise code comments to the local quality checker.
- Update README so readers know where to start and how the files connect.

## Acceptance Criteria

- Readers can understand what each major configuration block does without opening the reference doc first.
- Permission, TDC, tool, skill, testing, and review semantics are explicitly explained.
- YAML remains parseable after comments are added.
- No unrelated repository changes are touched.

## Phases

1. Context review - complete
2. Add comments and docs - complete
3. Validate YAML and summarize changes - complete

## Validation

- Parsed all edited YAML files with Ruby `YAML.load_file`.
- Parsed `.trismind/config.toml` with Python `tomllib`.
- Compiled `report_quality_checker.py` with `python3 -m py_compile`, then removed generated `__pycache__`.

## Risks

- YAML comments must not alter indentation or data shape.
- Existing uncommitted changes outside this demo must be left untouched.
