# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Repository Overview

This is a **documentation-only repository** for the Agent Store platform — a distributed AI Agent application platform (not a simple prompt shop or chatbot collection). It contains no source code.

## Key Documents

- **`Agent_Store_产品需求.md`** — Product Requirements Document (PRD) in Chinese. Defines the V2 product scope, user roles, core features, acceptance criteria, and governance model.
- **`Agent Store 技术架构 v 1.3.pdf`** — Technical Architecture v1.3 in Chinese. Contains system design, component specs, and implementation details.
- **`项目管理/`** — Project management folder (currently empty).

## Platform Architecture (from PRD/Architecture docs)

Agent Store has two execution environments with a unified product semantic:
- **Web (cloud)**: Store discovery + cloud-hosted agent runtime; files exchanged via upload/download
- **Desktop (macOS/Windows)**: Local agent runtime; workspace = authorized local directories

### Core Concepts

| Concept | Definition |
|---|---|
| **Agent** | A packaged "task-oriented intelligent application" with metadata, prompt/mode config, tool declarations, optional knowledge base, and result boundary declarations |
| **Session** | Container for a continuous user interaction; configures model, timeout/budget, workspace, and optional knowledge base |
| **Thread** | A single task execution instance; tracks tool call history, authorization decisions, progress, and delivery |
| **Mode** | Execution mode (Default / Plan / Auto / developer-defined); controls tool authorization behavior |
| **Workspace** | Authorized file scope — local directories on desktop, upload/download on cloud; semantics are unified across platforms |
| **TDC (Task Delivery Contract)** | Three-party (platform + developer + user) dynamic agreement defining what an agent is allowed to deliver; enforces semantic constraints on outputs |

### Permission Governance

Permissions gate agent capabilities across: workspace access, external network, HTTP calls, OS/system calls, file read/write, and high-risk tools. High-risk tool calls require an explicit approval flow before execution.

### TDC Semantic Constraints

The TDC enforces four constraint dimensions on agent deliverables:
1. **DoD (Definition of Done)** — output must substantively address the original prompt
2. **Persona/role constraints** — tone and depth must match the agent's declared persona
3. **Factual/hallucination constraints** — content referencing external sources must stay semantically consistent with those sources
4. **Red-line semantic constraints** — blocks substantively harmful advice at semantic level, not just keyword level

### Supply-Side (Developer) Flow

Developer submits Agent package → declares metadata, tools, result boundaries, knowledge base config → platform human review → approved → published → users install/run → developer iterates versions via review.

## V2 MVP Scope

In scope: Agent discovery/purchase/install/run, local + cloud execution, workspace authorization, visual task progress, developer submission + review, TDC result constraints.

Out of scope for V2: open third-party runtime extensions, user-defined MCP Servers as a formal feature, developer monetization settlement, exhaustive file format/tool coverage.
