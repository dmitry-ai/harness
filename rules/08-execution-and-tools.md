---
trigger: always_on
description: "Core execution invariants: deterministic tools, Red-First TDD, foreground lifecycle, Issue-First Git/worktree workflow"
---
# Execution
## EXEC-1
Use tools in [README-agent-tools.md](../scripts/README-agent-tools.md) (read for CLI flags) instead of one-off scripts; inspect Python APIs and `CODE-4` budgets via `harness.py code-outline` and large captures via `harness.py evidence-excerpt` / bounded `read_file` line slices to avoid `512K` context inflation and ad-hoc `python -c` probes.  
On Windows, use `C:/tools/cygwin/bin/bash.exe` (primary, via `stdin` under PowerShell) or `pwsh.exe`; `powershell.exe` (`5.1`) is prohibited.  
Collect external HTTP(S)/DOM via `harness.py collect|collect-http|collect-browser` (`--browser auto`); raw shell HTTP (`curl`/`urllib`/`requests`/`Invoke-WebRequest`) and `search_web` quotes are prohibited.  
After three fruitless searches, report the gap or justify a method change.  
A local Harness defect is never an external blocker: repair it via worktree and `install-global`, never hand it to the user.  
## EXEC-2
Satisfy `Issue-First` ([EXEC-5](#exec-5)) before tests or code in GitHub repos.  
Red-First TDD: write a behavioral test (no source-reading/stubs) and observe `Red` before editing code (`Green`).  
Test Ratchet: never delete, skip, or weaken tests without audited `RATCHET-OK` (`>= 30` chars via `harness.py ratchet-ok` or linked issue).  
Run targeted fail-fast tests (`-x`/`-f`, `WaitMsBeforeAsync: 10000`) during Red/Green inside linked worktrees and delegate the full test suite to `worktree-land` (or `harness.py run-tests` on `main`; `harness.py tdd-check`).  
All 6 gates use `diff_executability` (auto-skipping non-executable tests; requiring `--no-tests-reason` on executable diffs per [worktrees-and-testing.md](../scripts/docs/worktrees-and-testing.md)).  
Never close CLI/workflow issues or recommend mutating commands without a passing `shadow-replay`/live run (or untested warning).  
## EXEC-3
Never touch or close user browser tabs, kill the shared browser, or delete its locks; open agent tabs in the verified profile instead of asking the user.  
## EXEC-4
Follow the foreground-only lifecycle in [FILE-3](01-file-boundaries.md#file-3) with in-process timeouts; never attach `schedule` timers (`DurationSeconds`) to active `run_command` or `invoke_subagent` tasks.  
Serialize repo landings via `harness.py land-acquire --wait` / `land-release` (or `swarm` / `workspace: "share"`), exhausting foreground waits (`wait-repo`, `land-acquire --wait`, `answer-prepare --wait-timeout`) before escalating lock contention.  
## EXEC-5
Mandatory `Issue-First`: before creating or editing any test, code, or versioned deliverable in a GitHub-backed repository, state the problem in an open parent GitHub issue via `df_github_issue.py create` or register an existing open issue via `fetch` (inspect via `harness.py issue-first-check`).  
Follow [df-github-issue](../skills/df-github-issue/SKILL.md) (read before issue actions) for `--body-file`, `--parent <N>` (`>= 2` subtasks only; never a sole child or bundled tasks), [issue-comments.md](../references/code-formatting/issue-comments.md), URL-only commits, `git push`, `harness.py repo-tag` (`YYYY-MM-DD`) on closing commits ([LINK-6](02-link-standards.md#link-6)), and `close` without `--no-verify`.  
Isolate concurrent repository work—and unconditionally all edits in Harness—inside a linked worktree (`harness.py worktree-begin` / `worktree-land`), executing `build-native` and `install-global` only on `main`; run read-only Git checks with `--no-optional-locks` (or `harness.py git-read`).  
Maintain sibling parity for declared `similar_projects` peers in [paths.json](../paths.json) (update peer code, file a peer issue, or record `harness.py similar-project-exempt`), and finalize every turn via [turn-completion.md](../references/turn-completion.md#answer-preparation) (`answer-prepare`, running `recover-checkpoint` if compacted).  
## EXEC-6
Before accessing any authenticated portal or session cookie/token, read [authenticated-access.md](../skills/upwork-init/references/authenticated-access.md) and restrict external actions to explicit instructions under [SCOPE-2](00-scope.md#scope-2).  
