<!-- 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028 -->  
# Execution and Red-First TDD Canonical Specification

This specification provides the uncompressed canonical contract backing [EXEC-1](../../rules/08-execution-and-tools.md#exec-1) through [EXEC-5](../../rules/08-execution-and-tools.md#exec-5).  
Core preventive invariants remain in [08-execution-and-tools.md](../../rules/08-execution-and-tools.md) while complete operational procedures, edge cases, and restored enforcement clauses live here without the `always_on` byte ceiling.  

## EXEC-1

1. Use deterministic shared tools in [README-agent-tools.md](../../scripts/README-agent-tools.md) (read for exact CLI flags) instead of writing one-off scripts inside project workspaces.  
1. Inspect Python APIs and `CODE-4` budgets via `harness.py code-outline` and inspect large evidence captures via `harness.py evidence-excerpt` or bounded `read_file` line slices to avoid `512K` context inflation, ad-hoc `python -c` probes, and needless `bash << 'EOF'` heredocs.  
1. On Windows, run shell commands via `C:/tools/cygwin/bin/bash.exe` (via `stdin` under PowerShell) or `pwsh.exe`; legacy `powershell.exe` (`5.1`) is strictly prohibited.  
1. Collect external HTTP(S) responses and rendered DOM exclusively via `harness.py collect|collect-http|collect-browser` (`--browser auto`); raw shell HTTP clients (`curl`, `urllib`, `requests`, `Invoke-WebRequest`) and `search_web` snippet quotes are strictly prohibited.  
1. After three fruitless searches on the same query, report the evidence gap or justify a concrete method change rather than repeating identical lookups.  
1. A local Harness defect or regression (`GuardedCdp`, `M-2A`, gates, `harness.py`) is never an external blocker: open an issue, fix it in an isolated linked worktree with Red-First behavioral tests, run `install-global` on `main`, finish the original user task, and never hand manual commands or browser clicks to the user (`--blocked-report` is rejected for local Harness defects).  
<!-- 2026-12-28 "Document RFC 8259 JSONL framing and cross-repo self-repair invariants": https://github.com/dmitry-ai/harness/issues/1155 -->  
1. Parse every Harness JSONL transcript, rollout, receipt, and ledger stream strictly through RFC 8259 LF-only `JsonlLineCodec` (never `.splitlines()`, text-mode `open('r')`, or `Path.read_text()`, enforced by `JsonlSplitlinesBanSpecification` in PreToolUse and Git pre-commit hooks), and serialize CLI JSON stdout through `JsonControlCharEscaper` so U+0085, U+2028, U+2029, and C1 control characters are emitted as `\uXXXX` escapes.  
1. During cross-repository Harness self-repair from a client workspace, `SelfRepairContextSpecification` exempts active `dmitry-ai/harness` blocker repair from subagent concurrency pacing while `CrossRepoReceiptLocator` and `ExecutionReceiptRepository` aggregate primary and foreign `execution-receipts.jsonl` streams across PreToolUse, checkpoints, worktree-land parity, and completion checks.  

## EXEC-2

1. Satisfy `Issue-First` ([EXEC-5](#exec-5)) before creating or modifying any test, production code, or versioned deliverable in a GitHub-backed repository.  
1. Follow strict Red-First TDD: write a behavioral test (no source-reading assertions and no stub-only placeholders) and observe a genuine `Red` failure before editing production code to reach `Green`.  
1. Place all tests strictly in numbered Journal-mirrored modules `tests/<A>–<B>/<N>.py` (`< 300` executable SLOC per file, one single `class T<N>(unittest.TestCase):`, contextual date+issue headers on both the class and every test method, test methods `t1`..`tM` each `<= 20` executable SLOC, McCabe complexity `<= 8`, and `<= 4` parameters, plus descriptive `_helper` methods).  
1. Consolidate new tests into the existing numbered module covering the same `# @used-by` component before opening a new test file, provided the module remains under `< 300` SLOC.  
1. Every test (`setup + call + teardown`) executes under `HermeticTestFirewall` and MUST finish in `<= 0.100s` (`PerTestDurationPlugin` / `PerTestDurationGate`), with zero `RATCHET-OK` duration waivers, zero spawned subprocesses, `sleep 0.0s` via `FakeClock` or `os.utime`, and genuine behavioral assertions enforced by `TestQualityHygieneCheck` (no live `rules/` or `skills/` prose reads).  
1. Test Ratchet: never delete, skip, or weaken existing assertions or tests without an audited `RATCHET-OK` rationale (`>= 30` characters via `harness.py ratchet-ok` or a linked GitHub issue).  
1. Run targeted fail-fast tests (`-x`/`-f`, `WaitMsBeforeAsync: 10000`) during Red/Green iteration inside linked worktrees and delegate mandatory full-suite verification to `worktree-land` (or `harness.py run-tests` on `main`; verify TDD state via `harness.py tdd-check`).  
1. All six test gates classify diffs via `diff_executability` (auto-skipping suites on non-executable diffs and requiring `--no-tests-reason` on executable diffs per [worktrees-and-testing.md](../../scripts/docs/worktrees-and-testing.md)).  
1. Never close CLI or workflow issues or recommend mutating commands to the user without a passing `shadow-replay` or live verification run (or an explicit untested warning when live execution is outside task scope).  

## EXEC-3

<!-- 2026-12-27 "Codify dedicated Chrome window isolation mandate in EXEC-3 rules": https://github.com/dmitry-ai/harness/issues/1126 -->  
1. Never touch, navigate, or close user browser tabs, never inject agent tabs into existing user Chrome windows, never kill the shared browser process, and never delete its lock files.  
1. Open every agent browser tab strictly inside a dedicated separate Chrome window in the verified automation profile instead of asking the user to open pages or perform clicks manually: use the `Harness` extension broker's dedicated unfocused normal window pool (`chrome.windows.create({focused: false, type: 'normal'})`), `DedicatedWindowTargetCreator` (`Target.createTarget` with `newWindow: true`), or `OpenerTabCreator` (`noopener,popup=yes`), and never attach an agent tab to a user's existing window.  

## EXEC-4

1. Follow the foreground-only execution lifecycle in [FILE-3](../../rules/01-file-boundaries.md#file-3) with bounded in-process timeouts; never attach `schedule` timers (`DurationSeconds`) to active `run_command` or `invoke_subagent` tasks.  
<!-- 2026-12-29 "Codify two-tier fail-closed worktree-land admission in Harness rules and docs": https://github.com/dmitry-ai/harness/issues/1275 -->  
1. Serialize repository landings via two-tier fail-closed FIFO admission (`WorkerSemaphore.full_suite_slot` at host level + `LandingQueue` / `LandingLease` heartbeat / `CooperativeBatchCoordinator` Flat Combining at repository level), exhausting foreground waits (`wait-repo`, `land-acquire --wait`, `worktree-land --wait-ticket <ticket_id> [--repo <repo>]` on `stage: "queued_pending"`, and `answer-prepare --wait-timeout`) before escalating lock contention.  
1. Never use ad-hoc shell `sleep` loops, multi-minute randomized wait delays, or manual `--workers 1` downgrades around `worktree-land`; use `--shell-wait-budget <S>` for bounded shell calls and resume the returned `ticket_id` via `--wait-ticket <ticket_id>`.  

## EXEC-5

1. Mandatory `Issue-First`: before creating or editing any test, code, or versioned deliverable in a GitHub-backed repository, open a parent GitHub issue via `df_github_issue.py create` or register an existing open parent issue via `df_github_issue.py fetch` (inspect status via `harness.py issue-first-check`).  
<!-- 2026-12-29 "Trim rules/08-execution-and-tools.md via verified RULE_EXTRACT into execution-and-tdd.md": https://github.com/dmitry-ai/harness/issues/1202 -->  
1. Follow [df-github-issue](../../skills/df-github-issue/SKILL.md) (read before issue actions) for UTF-8 `--body-file` inputs, `--parent <N>` decomposition (`>= 2` autonomous subtasks only; never create a sole child sub-issue or bundle unrelated subtasks into one issue), atomic issue scope enforcement via `Linter.lint_issue_scope` (`exec5.issue_atomic_scope`), [issue-comments.md](../code-formatting/issue-comments.md), URL-only commit messages, `git push`, daily `harness.py repo-tag` (`YYYY-MM-DD` / `YYYY-MM-DD--<N>`, [LINK-6](../../rules/02-link-standards.md#link-6)), and `close` without `--no-verify`.  
1. Isolate concurrent repository work—and unconditionally all edits in Harness—inside linked worktrees via `harness.py worktree-begin` and `harness.py worktree-land`, retiring abandoned worktrees strictly through `harness.py worktree-cleanup` (rather than raw `git worktree remove` or shell directory deletion) so locking-process diagnostics are preserved, running `build-native` and `install-global` strictly on `main`, and running read-only Git checks with `--no-optional-locks` (or `harness.py git-read`).  
1. Pass `--include-code-rules` to `harness.py worktree-begin` (or read [11-code-formatting.md](../../rules/11-code-formatting.md) in full per active turn/post-compaction window) so `OnDemandRuleReadGate` (`gate.on_demand_rule_read`) verifies fresh code-rule presence before the first code or markup mutation; active `apps/<app>/rules/*.md` modules follow the same per-window disclosure check.  
1. Maintain sibling parity for declared `similar_projects` peers in [paths.json](../../paths.json) (update peer code, open a peer issue, or record `harness.py similar-project-exempt`), and finalize every turn via [turn-completion.md](../turn-completion.md#answer-preparation) (`answer-prepare`, running `recover-checkpoint` immediately after context compaction).  