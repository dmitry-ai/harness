---
trigger: always_on
description: "Core execution invariants: deterministic tools, Red-First TDD, foreground lifecycle, Issue-First Git/worktree workflow"
---
# Execution
## EXEC-1
Use tools in [README-agent-tools.md](../scripts/README-agent-tools.md) (read for CLI flags) instead of one-off scripts; inspect code/CODE-4 via `harness.py code-outline` and large captures via `harness.py evidence-excerpt` / bounded `read_file` slices (avoid `512K` inflation, `python -c` probes, and needless `bash << 'EOF'`).  
On Windows, use `C:/tools/cygwin/bin/bash.exe` (via `stdin` under PowerShell) or `pwsh.exe`; `powershell.exe` (`5.1`) is prohibited.  
Collect HTTP(S)/DOM via `harness.py collect|collect-http|collect-browser` (`--browser auto`); raw shell HTTP (`curl`/`urllib`/`requests`/`Invoke-WebRequest`) and `search_web` quotes are prohibited.  
After three fruitless searches, report the gap or justify a method change; a local Harness defect is never an external blocker: fix via worktree with Red-First tests, run `install-global`, finish the original task, and never hand it to the user (`--blocked-report` rejected; full rules in [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-1) when executing tools).  
## EXEC-2
Satisfy `Issue-First` ([EXEC-5](#exec-5)) before tests/code in GitHub repos; Red-First TDD: write a behavioral test (no source-reading/stubs) and observe `Red` before `Green`.  
Place tests strictly in numbered modules `tests/<A>–<B>/<N>.py` (`< 300` SLOC, single `class T<N>(unittest.TestCase):`, `t1`..`tM` `<= 20` SLOC, McCabe `<= 8`, class+method date+issue headers, `_helper` methods, consolidating into the module covering the same `# @used-by` owner before opening a new file); every test (`setup + call + teardown`) MUST finish in `<= 0.100s` (zero waivers, zero subprocesses, `sleep 0.0s`, real behavioral assertions per [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-2)), and Test Ratchet forbids deleting, skipping, or weakening tests without audited `RATCHET-OK` (`>= 30` chars).  
Run fail-fast tests (`-x`/`-f`, `WaitMsBeforeAsync: 10000`) during Red/Green in worktrees; delegate mandatory full-suite verification to `worktree-land` (`run-tests` on `main`; `tdd-check`).  
All 6 gates use `diff_executability` (`--no-tests-reason` on executable diffs per [worktrees-and-testing.md](../scripts/docs/worktrees-and-testing.md)); verify CLI/workflow fixes and mutating commands via `shadow-replay`/live run (or explicit untested warning).  
## EXEC-3
Never touch or close user browser tabs, kill the shared browser, or delete its locks; open agent tabs in the verified profile instead of asking the user.  
## EXEC-4
Follow [FILE-3](01-file-boundaries.md#file-3) foreground-only lifecycle with in-process timeouts; never attach `schedule` timers (`DurationSeconds`) to active tasks/subagents.  
Serialize repo landings via `land-acquire --wait` / `land-release` (or `swarm` / `workspace: "share"`), exhausting foreground waits (`wait-repo`, `land-acquire --wait`, `answer-prepare --wait-timeout`) before escalating.  
## EXEC-5
Mandatory `Issue-First`: open or register (`fetch`) a parent GitHub issue before tests/code/deliverables (`issue-first-check`).  
Follow [df-github-issue](../skills/df-github-issue/SKILL.md) (read before issue actions) for `--body-file`, `--parent <N>` (`>= 2` subtasks only; never a sole child or bundled tasks), [issue-comments.md](../references/code-formatting/issue-comments.md), URL-only commits, `git push`, `repo-tag` (`YYYY-MM-DD`, [LINK-6](02-link-standards.md#link-6)), and `close` without `--no-verify`.  
Enforce atomic scope via `Linter.lint_issue_scope` (`exec5.issue_atomic_scope`).  
Isolate concurrent work—and all Harness edits—in linked worktrees (`worktree-begin --include-code-rules` / `worktree-land`), running `build-native` and `install-global` only on `main`; run read-only Git with `--no-optional-locks` (`git-read`).  
Maintain `similar_projects` parity ([paths.json](../paths.json): update peer, file issue, or `similar-project-exempt`), and finish every turn via [turn-completion.md](../references/turn-completion.md#answer-preparation) (`answer-prepare`, `recover-checkpoint` if compacted).  
## EXEC-6
Before accessing any authenticated portal or session cookie/token, read [authenticated-access.md](../skills/upwork-init/references/authenticated-access.md) and restrict external actions to explicit instructions ([SCOPE-2](00-scope.md#scope-2)).  
