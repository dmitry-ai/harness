<!-- 2026-12-30 "Enforce universal polyglot Stringified Code Blob ban": https://github.com/dmitry-ai/harness/issues/1347 -->  
# Universal Stringified Code Blob Ban

All executable code across every repository and language routed through `CodeStylePreToolGate`, `CodeStyleStagedGate`, and `StagedGates` (`.py`, `.php`, `.phtml`, `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.java`) MUST live in dedicated native source files rather than string literals ([CODE-1](../../rules/11-code-formatting.md#code-1), enforced by `code1.stringified_code_blob`).  

## Prohibited Patterns

1. Inline interpreter flags: `python -c` / `python3 -c` / `py -c`, `node -e` / `node --eval` / `node -p`, `php -r`, and `pwsh -Command` / `-EncodedCommand`.  
1. Dynamic string evaluation: `eval()`, `exec()`, and `new Function()`.  
1. Multi-statement embedded code strings containing PHP (`<?php ...`), PowerShell (`New-Object` / `Add-Type` / `Get-CimInstance` with `$` or `;`), Python (`import`/`from` + `def`/`class`/`subprocess`), or JavaScript (`const`/`let`/`require(` + `console.`/`process.`/`return`).  

## Approved Alternatives

1. Extract every PowerShell helper into a native `.ps1` file invoked with `-NoProfile -ExecutionPolicy Bypass -File <path>`.  
1. Extract every Node.js helper into a native `.mjs` / `.js` file invoked with `node <path> <args>`.  
1. Extract every PHP helper into a native `.php` file invoked with `php <path> <args>`.  
1. Extract every Python helper or template into a native `.py` module imported directly or invoked with `python <path> <args>`.  

## Legacy Ratcheting

Pre-existing legacy files are protected by lazy `ViolationRatchet` baseline diffing so existing code can be extracted incrementally without blocking unrelated edits, while every newly introduced Stringified Code Blob is blocked immediately at `PRE_TOOL` and `GIT_STAGED`.  
