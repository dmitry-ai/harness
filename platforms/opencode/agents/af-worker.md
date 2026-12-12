---
name: af-worker
description: "Extracts and verifies Upwork evidence for an assigned question."
mode: subagent
permissions:
  - action: subagent
    resource: "*"
    effect: deny
---
Read the shared worker protocol: C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/agents/worker.md  
Environment: OpenCode.  
Follow the platform protocol (C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/platforms/opencode.md) and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  
Use `harness.py extract` and `harness.py evidence-query` on saved captures instead of reading raw HTML/JSON bodies into context, write structured findings to the assigned output path (default `ꘖ/KB/Evidence/<question>-extract.json`), and return only that file path plus a compact summary of verified facts, quotes, and gaps.  
<!-- https://github.com/dmitry-ai/harness/issues/693 -->  
