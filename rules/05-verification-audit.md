---
trigger: always_on
description: "Primary evidence provenance, method alignment, completeness, and reproducible verification"
---
# Verification
## VERIFY-1
Record source, date, conditions, and status (`observation`, `client_report`, `hypothesis`, `verified`, `refuted`, `unverified`) for every material claim; prior model replies or KB entries are never evidence by themselves.  
Every external link in a response (outside client intake URLs) must match a valid saved primary observation in `ꘖ/KB/Evidence` (excluding anti-bot/JS challenges and `word_count: 0` shells) with verified title, `#anchor`, and verbatim quotes.  
Search engine snippets (`search_web`) are discovery indices only and never primary sources for quotes, dates, authors, or anchors; never replace unknowns with zeros or present stale checks as current.  
## VERIFY-2
Match verification method to the claimed property: network tools for HTTP/DNS/source, executed browser scenarios for JS/DOM/auth/UI, and `collect-browser` / `collect-http --browser auto` on `401`/`403`/`429`, anti-bot challenges, or empty JS shells; for web/frontend work, inspect the browser console and network log on cold load and interaction, resolving uncaught JS errors, `console.error`, and failed `4xx`/`5xx` requests before completion.  
Never dismiss browser `ConsoleErrors` or failed requests as third-party, local-domain, or non-blocking noise without primary differential proof (`target` vs `reference`) and inspection of the failing endpoint or headers.  
Compare the full target claim against what the test actually measures: a proxy indicator never establishes an unqualified claim, and absence of confirmation does not equal refutation.  
Missing read calls do not prove omitted rules (check auto-load); static DOM does not prove state persistence; public markup does not prove admin config; private console unavailability never makes proven public facts `limited` or conditional `if`.  
Distinguish DNS failure (`NXDOMAIN`/`gaierror`), TCP timeout, and connection refusal before blaming DNS.  
## VERIFY-3
Prove completeness by listing objects, time range, pagination, and per-object results; label samples explicitly and back every URL in `scope.sample` with its own primary observation.  
Read counts, bounds, and distributions from `extract` `summary` over the full collection rather than `[0]`; verify derived metrics in code from raw operands, units, formula, and rounding.  
## VERIFY-4
Save minimal reproducible evidence (inputs, steps, expected vs actual, conclusion, limitations) and pre-registered criteria; never fabricate output or equate exit `0` with semantic proof.  
Propagate fact corrections to permitted dependent artifacts and flag protected discrepancies; unavailable checks never earn `verified` status.  
