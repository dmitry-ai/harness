---
trigger: always_on
description: "Core execution invariants: deterministic tools, Red-First TDD, foreground lifecycle, Issue-First Git/worktree workflow"
---
# Execution
## EXEC-1
Use shared tools in [README-agent-tools.md](../scripts/README-agent-tools.md) (for CLI flags) instead of one-off scripts; inspect code via `code-outline` and large captures via `evidence-excerpt` or bounded `read_file` slices (no `python -c` or `bash << 'EOF'`).  
On Windows, run `C:/tools/cygwin/bin/bash.exe` or `pwsh.exe` (`powershell.exe` `5.1` prohibited); collect HTTP(S)/DOM via `harness.py collect|collect-http|collect-browser` (`--browser auto`; raw shell HTTP and `search_web` quotes prohibited).  
After three fruitless searches, report the gap or change method; fix local Harness defects via worktree with Red-First tests and `install-global`, never handing to the user (`--blocked-report` rejected; see [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-1) when running shell tools or self-repair).  
## EXEC-2
Satisfy `Issue-First` ([EXEC-5](#exec-5)) before tests/code in GitHub repos; write a Red-First behavioral test (no source-reading/stubs) and observe `Red` before `Green`.  
Place tests in numbered `tests/<A>–<B>/<N>.py` (`< 300` SLOC, `class T<N>(unittest.TestCase):`, `<= 20` SLOC, McCabe `<= 8`, date+issue headers, consolidating by `# @used-by`); every test MUST finish in `<= 0.100s` (zero waivers, zero subprocesses, `sleep 0.0s`, Test Ratchet bans weakening without `RATCHET-OK`).  
Run fail-fast targeted tests (`-x`/`-f`) in worktrees, delegating full-suite runs to `worktree-land` and verifying CLI/workflow fixes via `shadow-replay` or live runs (full contract in [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-2) when writing or running tests).  
## EXEC-3
Never touch or close user browser tabs, inject agent tabs into user Chrome windows, kill the shared browser, or delete its locks; open every agent tab strictly in a dedicated separate Chrome window (`Harness` broker / `newWindow: true`) in the verified profile.  
## EXEC-4
Follow [FILE-3](01-file-boundaries.md#file-3) foreground-only lifecycle; never attach `schedule` timers to active tasks/subagents, serialize landings via cooperative FIFO tickets (`--shell-wait-budget`/`--wait-ticket`) without ad-hoc sleeps or `--workers 1` downgrades, and exhaust foreground waits before escalating (see [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-4) for lock/lease procedures).  
## EXEC-5
Mandatory `Issue-First`: open or `fetch` a parent GitHub issue before tests, code, or deliverables (`issue-first-check`).  
Follow [df-github-issue](../skills/df-github-issue/SKILL.md) (before issue actions) for `--body-file`, `--parent <N>` (`>= 2` subtasks), bidirectional cross-repo `--related <urls>` linkage (`CrossRepoIssueLinkageSpecification`), atomic scope, URL-only commits, `git push`, daily `repo-tag` ([LINK-6](02-link-standards.md#link-6)), and `close` without `--no-verify`.  
Isolate concurrent work and all Harness edits in linked worktrees (`worktree-begin --include-code-rules` / `worktree-land`), running `build-native`/`install-global` only on `main` and read-only Git with `--no-optional-locks`; maintain `similar_projects` parity and finish via [turn-completion.md](../references/turn-completion.md#answer-preparation) (full lifecycle in [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-5) before Git or worktree actions).  
## EXEC-6
Before accessing any authenticated portal or session cookie/token, read [authenticated-access.md](../skills/upwork-init/references/authenticated-access.md) and restrict external actions to explicit instructions ([SCOPE-2](00-scope.md#scope-2)).  
