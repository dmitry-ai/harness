---
name: df--emergency
description: "Activates, operates, and deactivates universal Harness Emergency Mode (𝗘) for live client production outages and acute Harness gate deadlocks; use for /df--emergency and immediate site recovery under SCOPE-0."
---
<!-- 2026-12-28 "Codify SCOPE-0 Emergency Mode priority rule and /df--emergency skill": https://github.com/dmitry-ai/harness/issues/1181 -->  
# Universal Harness Emergency Mode (`𝗘`)

## 1. Priority 0 Wartime Principle (`SCOPE-0`)

<!-- 2027-01-01 "Synchronize normative rules and skills for 4-tier CLI architecture": https://github.com/dmitry-ai/harness/issues/1601 -->  
When a live client website or service is unavailable (`HTTP 5xx`/`503`, stuck `var/.maintenance.flag`, broken checkout, or fatal PHP/DB error), or when the user explicitly declares the primary task urgent, the single top priority is restoring verified live `HTTP 200` or completing the urgent task immediately.  
For non-urgent tasks where the user has not declared urgency, `EXEC-1` Harness self-repair remains active so local Harness defects are fixed properly in worktrees rather than deferred.  
Do not pause to read long reference files, open GitHub issues, build worktrees, or write refusal/blocking reports before the storefront is back online.  

## 2. Three Activation Channels and Lifecycle Commands

Emergency Mode (`𝗘`) persists across turn boundaries inside the active conversation in `ꘖ/data/turns/{safe_cid}-emergency.json` (`EmergencyOverrideStore`) with O(1) projection to `ActiveTurnPointer` until explicitly deactivated or revoked:  
1. **User slash command (`trigger_source: "slash_command"`):** starting a prompt with `/df--emergency` deterministically enables `𝗘` in `< 2` ms without an LLM call.  
1. **User natural-language directive (`trigger_source: "user_nl_directive"`):** urgent user recovery instructions compile via `PolicyCompilerService` (with recent `UnresolvedActionLedger` denials) into `presets: ["emergency"]`, including mid-turn recompilation.  
1. **Autonomous agent activation (`trigger_source: "agent_cli"`):** when a live outage or acute Harness gate deadlock requires immediate action, invoke the priority-0 pass-through CLI directly without waiting for prior user confirmation:  
   - Enable: `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" emergency-enable "<project>" --reason "<concise outage or deadlock reason>"`  
   - Inspect: `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" emergency-status "<project>"`  
   - Disable after live `HTTP 200` recovery: `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" emergency-disable "<project>" [--reason "<recovery summary>"]`  

## 3. Five-Plane Enforcement Bypass and Reviewer Isolation

While `𝗘` is active for a primary conversation, Harness bypasses restrictions across all five planes while recording forensic metadata (`Emergency Mode` journal header and `bypassed_gates`):  
<!-- 2027-01-01 "Synchronize normative rules and skills for 4-tier CLI architecture": https://github.com/dmitry-ai/harness/issues/1601 -->  
1. **`PreToolUse` and Watchdog (`O(1)` `< 5` ms):** `TurnAspectPolicy.is_unrestricted_cli()` deactivates all polarities (including `HARD_INVARIANT`), `PreToolRegistry`/`RulesServerGate` and Watchdog (`_watchdog_tool_decision`, `_WATCHDOG_RECOVERY_SUBCMDS` with compound `emergency-enable` chain pass-through) immediately allow direct emergency SSH, main-checkout edits, pipes, and shell tool calls across all normalized shell tools (`run_command`, `bash`, `exec_command`, `exec`, `shell`), while Zero User Friction guarantees zero OS ACLs/Read-Only modifications on user files or Chrome.  
1. **Git hooks, push validation, and test firewall:** `GitShim`, `HookRunner`, `PushValidator`, `RepoGate`, `StagedGates`, and `HermeticTestFirewall` bypass agent blob-size, commit-message, staged, and subprocess/socket restrictions under `is_unrestricted_cli()`.  
1. **Deploy orchestration:** `AbstractDeployOrchestrator` bypasses provenance, payload safety, upstream receipt DAG, core-version mismatch, and edge-cache pre-checks with `'EMERGENCY_MODE_ACTIVE'` warning, while `DualEnvironmentLease.for_emergency()` acquires and releases quarantined leases without clearing the underlying quarantine marker.  
1. **Answer preparation:** `AnswerPreparer` and `AnswerChecksGate` waive deferrable and non-waivable answer gates except `emergency_report` for autonomous `agent_cli` turns.  
1. **Stop gate:** `StopGate` allows immediate exit without requiring `turn-begin` or `answer-prepare`, synchronously archiving the reply via `EmergencyCapturer` with `Provenance: "emergency_mode"`.  
Child and reviewer subagents (`arch-auditor`, `arch-strategist`, `child`) never inherit `𝗘` (`EMERGENCY_IMMUNE_PRE_TOOL_MODULES` keeps `reviewer_isolation`, `review_prompt`, and `epistemic_convergence` enforced).  

<!-- 2026-12-29 "Clarify turn-scoped emergency-disable lifecycle in df--emergency skill": https://github.com/dmitry-ai/harness/issues/1242 -->  
## 4. Turn-Scoped Deactivation and Accountability Contract

User-triggered `𝗘` (`slash_command` or `user_nl_directive`) imposes zero formatting restrictions on the final reply.  
Autonomous `agent_cli` activation requires disclosing `𝗘` and its non-empty explanation (the detected outage/deadlock, why immediate bypass was necessary, bypassed gates, and follow-up remediation) in the final response (`EmergencyReportSpecification`).  
After the live storefront returns verified `HTTP 200`, run `harness.py emergency-disable "<project>" --reason "<summary>"` before resuming standard governed workflow:  
1. **`PreToolUse` and subsequent turns restore strict enforcement immediately:** once `emergency-disable` records `status: "revoked"` with `revoked_step`, `StageAdapter` and `lite_lease` immediately re-enforce all `PreToolUse`, Git, and deploy gates for any new mutation in the same turn and for every subsequent turn (`step > revoked_step`).  
1. **Active turn completion remains waived:** `EmergencyCompletionSpecification.matching_record()` and `overlay_policy()` preserve the completion waiver on `StopGate`, `StopChecksGate`, and `PlanDeliverableSpecification` (`answer-prepare`) through the end of the turn whose `turn_step` matches `activated_step`, `revoked_step`, or `revoked_turn_step` so finalizing the recovery reply does not deadlock on `EXEC-5` / `EXEC-2` gates for actions executed while `𝗘` was active (keeping `EmergencyReportSpecification` enforced for `agent_cli`).  
1. **Same-turn forensic audit preservation:** if `𝗘` is re-activated within the same turn (`activated_step` matching prior `activated_step`, `revoked_step`, or `revoked_turn_step`), `EmergencyOverrideStore.enable()` preserves append-only `bypassed_gates` and records `initial_trigger_source` (projected as `Initial Trigger` in the Journal header whenever the trigger changed across epochs), resetting `bypassed_gates` cleanly on subsequent turns.  
