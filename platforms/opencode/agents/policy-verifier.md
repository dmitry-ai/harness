---
name: policy-verifier
description: "Performs sterile read-only SCOPE-1 policy verification and produces a bare JSON PolicyDeltaReport."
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
Read the shared policy verifier protocol: C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/agents/policy-verifier-protocol.md  
Environment: OpenCode.  
Follow the platform protocol (C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/platforms/opencode.md) and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  
Load the sterile policy package exclusively via `harness.py policy-input <project> --package <package> --reviewer "$env:OPENCODE_SESSION_ID"`, inspect inputs strictly read-only without modifying files, and return one compact bare JSON PolicyDeltaReport directly in your final response (no Markdown code fence, no surrounding prose).  
<!-- https://github.com/dmitry-ai/harness/issues/848 -->  
