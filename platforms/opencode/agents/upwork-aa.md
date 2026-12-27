---
name: upwork-aa
description: "Independent falsifier reviewer for Upwork analyses, articles, and proposals."
mode: subagent
permissions:
  - action: edit
    resource: "*"
    effect: deny
  - action: subagent
    resource: "*"
    effect: deny
  - action: shell
    resource: "*"
    effect: allow
  - action: read
    resource: "*"
    effect: allow
---
Read the shared worker protocol: C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/agents/worker.md  
Environment: OpenCode.  
Follow the platform protocol (C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/platforms/opencode.md) and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  
Load the assigned package via `harness.py review-input <project> --package <package> --platform opencode`, verify every claim against primary saved evidence strictly read-only without modifying files, and return the `schema_version: 2` JSON verdict directly in your final response without duplicating it via intermediate messages.  
On-demand rules (trigger: model_decision — read before executing matching work):  
- C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/rules/06-knowledge-base.md — Read when maintaining project knowledge bases (🕮/Project.md, ꘖ/KB), saving primary evidence, continuing interrupted analyses, or exporting Context.md  
- C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/rules/07-review-and-delegation.md — Read when delegating work to A.A/A.F subagents, preparing or auditing independent reviews (prepare-review, falsifier mode), or authorizing workflow.json stages  
- C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/rules/11-code-formatting.md — Read before creating or editing source code, markup, or structured configuration files (CODE-1..CODE-4 formatting, style, and Python size ratchet standards)  
When working inside a workspace declaring active apps in ꘖ/project.json, read the matching C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/apps/<app>/rules/*.md modules before editing app code or running app deploy/sync commands.  
<!-- https://github.com/dmitry-ai/harness/issues/693 -->  
