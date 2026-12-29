# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import ast
# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
class TestPolicyInvariantSpecification:
	__ASPECT_CATALOG_PATH = 'scripts/Df/Harness/Aspect/AspectCatalog.py'
	__CODE_SIZE_PATH = 'scripts/Df/Harness/lib/code_size_ops.py'
	__DURATION_GATE_PATH = 'scripts/Df/Harness/Tdd/PerTestDurationGate.py'
	__DURATION_PLUGIN_PATH = 'scripts/Df/Harness/Receipt/PerTestDurationPlugin.py'
	__ENFORCEMENT_POLICY_PATH = 'scripts/Df/Harness/Gate/GateEnforcementPolicy.py'
	# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
	__HARD_TEST_ASPECTS = ('code3.test_structure_header', 'code4.test_quality_hygiene', 'code4.test_sleep_budget', 'code4.test_subprocess_guard')
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	__LAND_ESCALATION_PATH = 'scripts/Df/Harness/Git/LandTimeoutEscalationSpecification.py'
	__LAND_LEDGER_PATH = 'scripts/Df/Harness/Git/LandAttemptLedger.py'
	__NESTED_WORKER_FUNCS = frozenset({'full_suite_slot', 'slot_budget'})
	__POLICY_PATHS = frozenset({__ASPECT_CATALOG_PATH, __CODE_SIZE_PATH, __DURATION_GATE_PATH, __DURATION_PLUGIN_PATH, __ENFORCEMENT_POLICY_PATH, __LAND_ESCALATION_PATH, __LAND_LEDGER_PATH, 'scripts/Df/Harness/Aspect/Checks/StagedGatePolicyCheck.py', 'scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py', 'scripts/Df/Harness/TestRunner/WorkerSemaphore.py', 'scripts/Df/Harness/TestRunner/WorkerSlotQueue.py'})
	# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
	__RETIRED_LITERALS = frozenset({'targeted_bootstrap', 'test-timings.json', 'tier2_live'})
	__RETIRED_MODS = frozenset({'AstDiffImpactSelector', 'AstSymbolHasher', 'LandBootstrapPolicy', 'ModuleSubgraphCache', 'Phase1VerificationCache', 'TestDurationRatchet', 'TestImpactIndex', 'TestImpactRecorder'})
	__RETIRED_PATHS = frozenset({'scripts/Df/Harness/Git/LandBootstrapPolicy.py', 'scripts/Df/Harness/Git/Phase1VerificationCache.py', 'scripts/Df/Harness/Tdd/AstDiffImpactSelector.py', 'scripts/Df/Harness/Tdd/AstSymbolHasher.py', 'scripts/Df/Harness/Tdd/ModuleSubgraphCache.py', 'scripts/Df/Harness/Tdd/TestDurationRatchet.py', 'scripts/Df/Harness/Tdd/TestImpactIndex.py', 'scripts/Df/Harness/Tdd/TestImpactRecorder.py'})
	__RETIRED_TOKENS = ('AstDiffImpactSelector', 'AstSymbolHasher', 'LandBootstrapPolicy', 'ModuleSubgraphCache', 'Phase1VerificationCache', 'TestDurationRatchet', 'TestImpactIndex', 'TestImpactRecorder', 'targeted_bootstrap', 'test-timings.json', 'tier2_live')
	__SELF_PATH = 'scripts/Df/Harness/Gate/TestPolicyInvariantSpecification.py'
	__SLEEP_CHECK_PATH = 'scripts/Df/Harness/Aspect/Checks/TestSleepBudgetCheck.py'
	__STAGED_CHECK_PATH = 'scripts/Df/Harness/Aspect/Checks/StagedGatePolicyCheck.py'
	__WORKER_QUEUE_PATH = 'scripts/Df/Harness/TestRunner/WorkerSlotQueue.py'
	__WORKER_SEMAPHORE_PATH = 'scripts/Df/Harness/TestRunner/WorkerSemaphore.py'
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_aspect_catalog(tree: ast.AST, rel: str) -> list[str]:
		found: dict[str, dict[str, ast.AST]] = {}
		for node in ast.walk(tree):
			if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and 'AspectSpec' == node.func.id:
				kws = {kw.arg: kw.value for kw in node.keywords if kw.arg}
				aid = kws.get('id')
				if isinstance(aid, ast.Constant) and isinstance(aid.value, str):
					found[aid.value] = kws
		errs: list[str] = []
		# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
		for req in TestPolicyInvariantSpecification.__HARD_TEST_ASPECTS:
			kws = found.get(req)
			pol = kws.get('polarity') if kws else None
			pol_ok = isinstance(pol, ast.Attribute) and 'DEFAULT_ENFORCED' == pol.attr
			waiv_ok = bool(kws) and isinstance(kws.get('waivable'), ast.Constant) and True is kws['waivable'].value
			ratch_ok = bool(kws) and isinstance(kws.get('ratchet_legacy'), ast.Constant) and False is kws['ratchet_legacy'].value
			if not (pol_ok and waiv_ok and ratch_ok):
				errs.append(f'TEST-POLICY-INVARIANT ({rel}): {req} must remain DEFAULT_ENFORCED with waivable=True and ratchet_legacy=False')
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_code_size(tree: ast.AST, rel: str) -> list[str]:
		hits = TestPolicyInvariantSpecification.__collect_sealed_consts(tree, frozenset({'TEST_FUNC_SLOC_LIMIT', 'TEST_MCCABE_LIMIT'}))
		errs: list[str] = []
		if not TestPolicyInvariantSpecification.__valid_sealed_bound(hits.get('TEST_FUNC_SLOC_LIMIT', []), 1.0, 20.0, strict_low=False):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): TEST_FUNC_SLOC_LIMIT must be a single literal in [1, 20]')
		if not TestPolicyInvariantSpecification.__valid_sealed_bound(hits.get('TEST_MCCABE_LIMIT', []), 1.0, 8.0, strict_low=False):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): TEST_MCCABE_LIMIT must be a single literal in [1, 8]')
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_duration_gate(tree: ast.AST, rel: str) -> list[str]:
		errs = TestPolicyInvariantSpecification.__check_duration_file(tree, rel, check_cap=True)
		# 2026-12-29
		# "Enforce cross-process liveness invariants on landing and test-runner changes":
		# https://github.com/dmitry-ai/harness/issues/1249
		has_bar = any((TestPolicyInvariantSpecification.__is_barrier_call(n) for n in ast.walk(tree)))
		if not has_bar:
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): PerTestDurationGate must call exclusive_barrier during candidate confirmation')
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_duration_plugin(tree: ast.AST, rel: str) -> list[str]:
		return TestPolicyInvariantSpecification.__check_duration_file(tree, rel, check_cap=False)
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_duration_gate()`
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_duration_plugin()`
	@staticmethod
	def __check_duration_file(tree: ast.AST, rel: str, *, check_cap: bool) -> list[str]:
		sealed = frozenset({'HARD_MAX_TEST_SECONDS', 'MAX_CONFIRM_CANDIDATES'}) if check_cap else frozenset({'HARD_MAX_TEST_SECONDS'})
		hits = TestPolicyInvariantSpecification.__collect_sealed_consts(tree, sealed)
		errs: list[str] = []
		if not TestPolicyInvariantSpecification.__valid_sealed_bound(hits.get('HARD_MAX_TEST_SECONDS', []), 0.0, 0.100, strict_low=True):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): HARD_MAX_TEST_SECONDS must be a single literal in (0, 0.100]')
		if check_cap and (not TestPolicyInvariantSpecification.__valid_sealed_bound(hits.get('MAX_CONFIRM_CANDIDATES', []), 1.0, 25.0, strict_low=False)):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): MAX_CONFIRM_CANDIDATES must be a single literal in [1, 25]')
		if TestPolicyInvariantSpecification.__has_waiver_escape(tree):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): Duration enforcement forbids RatchetGuard or RATCHET-OK waivers')
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_enforcement_policy(tree: ast.AST, rel: str) -> list[str]:
		fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and 'can_defer_pre_tool_violation' == n.name), None)
		lits = {n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, str)} if None is not fn else set()
		return [] if {'CODE-3 (', 'CODE-4 ('}.issubset(lits) else [f'TEST-POLICY-INVARIANT ({rel}): can_defer_pre_tool_violation must block CODE-3 and CODE-4 deferral']
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_land_escalation(tree: ast.AST, rel: str) -> list[str]:
		tracked = TestPolicyInvariantSpecification.__extract_stage_literals(tree, '__TRACKED_TEST_STAGES')
		skipped = TestPolicyInvariantSpecification.__extract_stage_literals(tree, '__SKIP_RECORD_STAGES')
		errs: list[str] = []
		if 'duration_ratchet' not in tracked:
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): __TRACKED_TEST_STAGES must include duration_ratchet')
		if not {'lease_timeout', 'queued_pending', 'worker_slot_timeout'}.issubset(skipped):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): __SKIP_RECORD_STAGES must include lease_timeout, queued_pending, and worker_slot_timeout')
		return errs
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_land_ledger(tree: ast.AST, rel: str) -> list[str]:
		tracked = TestPolicyInvariantSpecification.__extract_stage_literals(tree, '__TEST_STAGES')
		return [] if 'duration_ratchet' in tracked else [f'TEST-POLICY-INVARIANT ({rel}): __TEST_STAGES must include duration_ratchet']
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.evaluate_source()`
	@staticmethod
	def __check_policy_file(tree: ast.AST, rel: str) -> list[str]:
		handlers = {
			TestPolicyInvariantSpecification.__ASPECT_CATALOG_PATH: TestPolicyInvariantSpecification.__check_aspect_catalog,
			TestPolicyInvariantSpecification.__CODE_SIZE_PATH: TestPolicyInvariantSpecification.__check_code_size,
			TestPolicyInvariantSpecification.__DURATION_GATE_PATH: TestPolicyInvariantSpecification.__check_duration_gate,
			TestPolicyInvariantSpecification.__DURATION_PLUGIN_PATH: TestPolicyInvariantSpecification.__check_duration_plugin,
			TestPolicyInvariantSpecification.__ENFORCEMENT_POLICY_PATH: TestPolicyInvariantSpecification.__check_enforcement_policy,
			# 2026-12-29
			# "Enforce cross-process liveness invariants on landing and test-runner changes":
			# https://github.com/dmitry-ai/harness/issues/1249
			TestPolicyInvariantSpecification.__LAND_ESCALATION_PATH: TestPolicyInvariantSpecification.__check_land_escalation,
			TestPolicyInvariantSpecification.__LAND_LEDGER_PATH: TestPolicyInvariantSpecification.__check_land_ledger,
			TestPolicyInvariantSpecification.__SLEEP_CHECK_PATH: TestPolicyInvariantSpecification.__check_sleep_budget,
			TestPolicyInvariantSpecification.__STAGED_CHECK_PATH: TestPolicyInvariantSpecification.__check_staged_policy,
			TestPolicyInvariantSpecification.__WORKER_QUEUE_PATH: TestPolicyInvariantSpecification.__check_worker_fail_open,
			TestPolicyInvariantSpecification.__WORKER_SEMAPHORE_PATH: TestPolicyInvariantSpecification.__check_worker_fail_open,
		}
		fn = handlers.get(rel)
		return fn(tree, rel) if None is not fn else []
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.evaluate_source()`
	@staticmethod
	def __check_retired_refs(tree: ast.AST, rel: str) -> list[str]:
		errs: list[str] = []
		for node in ast.walk(tree):
			if isinstance(node, ast.ImportFrom) and (any((m in str(node.module or '') for m in TestPolicyInvariantSpecification.__RETIRED_MODS)) or any((a.name in TestPolicyInvariantSpecification.__RETIRED_MODS for a in node.names))):
				errs.append(f'TEST-POLICY-INVARIANT ({rel}:{node.lineno}): Retired module import {node.module} is permanently forbidden')
			elif isinstance(node, ast.Import) and any((any((m in a.name for m in TestPolicyInvariantSpecification.__RETIRED_MODS)) for a in node.names)):
				errs.append(f'TEST-POLICY-INVARIANT ({rel}:{node.lineno}): Retired module import is permanently forbidden')
			# 2026-12-26 "Dismantle retired selective test caches and test-timings persistence": https://github.com/dmitry-ai/harness/issues/955
			elif isinstance(node, ast.Constant) and isinstance(node.value, str) and any((lit in node.value for lit in TestPolicyInvariantSpecification.__RETIRED_LITERALS)):
				hit = next((lit for lit in TestPolicyInvariantSpecification.__RETIRED_LITERALS if lit in node.value))
				errs.append(f'TEST-POLICY-INVARIANT ({rel}:{node.lineno}): Retired literal {hit!r} is permanently forbidden')
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_sleep_budget(tree: ast.AST, rel: str) -> list[str]:
		# 2026-12-26 "Enforce static AST test hygiene and zero-sleep budget": https://github.com/dmitry-ai/harness/issues/967
		hits = TestPolicyInvariantSpecification.__collect_sealed_consts(tree, frozenset({'MAX_SLEEP_SECONDS', 'MAX_WATCHDOG_SECONDS'}))
		errs: list[str] = []
		if not TestPolicyInvariantSpecification.__valid_sealed_bound(hits.get('MAX_SLEEP_SECONDS', []), 0.0, 0.0, strict_low=False):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): MAX_SLEEP_SECONDS must be a single literal equal to 0.0')
		if not TestPolicyInvariantSpecification.__valid_sealed_bound(hits.get('MAX_WATCHDOG_SECONDS', []), 0.0, 0.02, strict_low=True):
			errs.append(f'TEST-POLICY-INVARIANT ({rel}): MAX_WATCHDOG_SECONDS must be a single literal in (0, 0.02]')
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_staged_policy(tree: ast.AST, rel: str) -> list[str]:
		names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
		attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
		ok = 'TestPolicyInvariantSpecification' in names and 'evaluate_source' in attrs
		return [] if ok else [f'TEST-POLICY-INVARIANT ({rel}): StagedGatePolicyCheck must evaluate TestPolicyInvariantSpecification.evaluate_source']
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_policy_file()`
	@staticmethod
	def __check_worker_fail_open(tree: ast.AST, rel: str) -> list[str]:
		allow_nested = TestPolicyInvariantSpecification.__WORKER_SEMAPHORE_PATH == rel
		lines = TestPolicyInvariantSpecification.__walk_fail_open(tree, False, allow_nested)
		return [f'TEST-POLICY-INVARIANT ({rel}:{ln}): Unreserved fail-open admission (reserved=False) is permanently forbidden' for ln in lines]
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_code_size()`
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_duration_file()`
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_sleep_budget()`
	@staticmethod
	def __collect_sealed_consts(tree: ast.AST, sealed: frozenset[str]) -> dict[str, list[float | None]]:
		hits: dict[str, list[float | None]] = {}
		for node in ast.walk(tree):
			if isinstance(node, ast.Assign):
				val = TestPolicyInvariantSpecification.__literal_num(node.value)
				for tgt in node.targets:
					if isinstance(tgt, ast.Name) and tgt.id in sealed:
						hits.setdefault(tgt.id, []).append(val)
			elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in sealed:
				hits.setdefault(node.target.id, []).append(TestPolicyInvariantSpecification.__literal_num(node.value))
			elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id in sealed:
				hits.setdefault(node.target.id, []).append(None)
		return hits
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_land_escalation()`
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_land_ledger()`
	@staticmethod
	def __extract_stage_literals(tree: ast.AST, name: str) -> set[str]:
		out: set[str] = set()
		for node in ast.walk(tree):
			val: ast.AST | None = None
			if isinstance(node, ast.Assign) and any((isinstance(t, ast.Name) and name == t.id for t in node.targets)):
				val = node.value
			elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and name == node.target.id:
				val = node.value
			if None is not val:
				out.update((c.value for c in ast.walk(val) if isinstance(c, ast.Constant) and isinstance(c.value, str)))
		return out
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_duration_file()`
	@staticmethod
	def __has_waiver_escape(tree: ast.AST) -> bool:
		r = False
		for node in ast.walk(tree):
			if isinstance(node, ast.ImportFrom) and 'RatchetGuard' in str(node.module or ''):
				r = True
			elif isinstance(node, ast.Name) and node.id in ('RatchetGuard', 'ratchet_ok'):
				r = True
			elif isinstance(node, ast.Constant) and isinstance(node.value, str) and ('ratchet-ok' in node.value.lower() or 'ratchet_ok' in node.value.lower()):
				r = True
			if r:
				break
		return r
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__walk_fail_open()`
	@staticmethod
	def __is_banned_unreserved(node: ast.AST, allowed_scope: bool) -> bool:
		kv = TestPolicyInvariantSpecification.__node_kv_pairs(node)
		return False is kv.get('reserved') and not (allowed_scope and 'nested-worker' == kv.get('owner'))
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_duration_gate()`
	@staticmethod
	def __is_barrier_call(node: ast.AST) -> bool:
		return isinstance(node, ast.Call) and ((isinstance(node.func, ast.Attribute) and 'exclusive_barrier' == node.func.attr) or (isinstance(node.func, ast.Name) and 'exclusive_barrier' == node.func.id))
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__collect_sealed_consts()`
	@staticmethod
	def __literal_num(expr: ast.AST | None) -> float | None:
		return float(expr.value) if isinstance(expr, ast.Constant) and isinstance(expr.value, (int, float)) and (not isinstance(expr.value, bool)) else None
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__is_banned_unreserved()`
	@staticmethod
	def __node_kv_pairs(node: ast.AST) -> dict[str, object]:
		out: dict[str, object] = {}
		if isinstance(node, ast.Dict):
			for k, v in zip(node.keys, node.values):
				if isinstance(k, ast.Constant) and isinstance(k.value, str) and isinstance(v, ast.Constant):
					out[k.value] = v.value
		elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and 'dict' == node.func.id:
			for kw in node.keywords:
				if kw.arg and isinstance(kw.value, ast.Constant):
					out[kw.arg] = kw.value.value
		return out
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.evaluate_source()`
	# @used-by :meth:`TestPolicyInvariantSpecification.is_target()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		return str(rel_path or '').strip().replace('\\', '/').lstrip('./')
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_code_size()`
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_duration_file()`
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_sleep_budget()`
	@staticmethod
	def __valid_sealed_bound(vals: list[float | None], lo: float, hi: float, *, strict_low: bool) -> bool:
		v = vals[0] if 1 == len(vals) else None
		return None is not v and (lo < v if strict_low else lo <= v) and v <= hi
	# 2026-12-29
	# "Enforce cross-process liveness invariants on landing and test-runner changes":
	# https://github.com/dmitry-ai/harness/issues/1249
	# @used-by :meth:`TestPolicyInvariantSpecification.__check_worker_fail_open()`
	@staticmethod
	def __walk_fail_open(node: ast.AST, allowed_scope: bool, allow_nested: bool) -> list[int]:
		lines: list[int] = []
		next_ok = allowed_scope or (allow_nested and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in TestPolicyInvariantSpecification.__NESTED_WORKER_FUNCS)
		if TestPolicyInvariantSpecification.__is_banned_unreserved(node, next_ok):
			lines.append(int(getattr(node, 'lineno', 1)))
		for child in ast.iter_child_nodes(node):
			lines.extend(TestPolicyInvariantSpecification.__walk_fail_open(child, next_ok, allow_nested))
		return lines
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by tests/1–20/5.py::T5::t1
	# @used-by tests/1–20/5.py::T5::t10
	# @used-by tests/1–20/5.py::T5::t15
	# @used-by tests/1–20/5.py::T5::t16
	# @used-by tests/1–20/5.py::T5::t2
	# @used-by tests/1–20/5.py::T5::t7
	# @used-by tests/21–40/36.py::T36::t7
	@staticmethod
	def evaluate_source(source: str, *, rel_path: str) -> list[str]:
		rel = TestPolicyInvariantSpecification.__norm_rel(rel_path)
		errs: list[str] = []
		if TestPolicyInvariantSpecification.is_target(rel):
			if rel in TestPolicyInvariantSpecification.__RETIRED_PATHS:
				errs.append(f'TEST-POLICY-INVARIANT ({rel}): Retired test policy module cannot be restored')
			elif rel in TestPolicyInvariantSpecification.__POLICY_PATHS or any((tok in (source or '') for tok in TestPolicyInvariantSpecification.__RETIRED_TOKENS)):
				try:
					tree = ast.parse(source or '')
				except SyntaxError:
					tree = None
				if None is not tree:
					errs.extend(TestPolicyInvariantSpecification.__check_retired_refs(tree, rel))
					errs.extend(TestPolicyInvariantSpecification.__check_policy_file(tree, rel))
		return errs
	# 2026-12-26 "Enforce sub-100ms per-test duration gate and re-enable full suite": https://github.com/dmitry-ai/harness/issues/946
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`TestPolicyInvariantSpecification.evaluate_source()`
	# @used-by tests/1–20/5.py::T5::t2
	@staticmethod
	def is_target(rel_path: str) -> bool:
		rel = TestPolicyInvariantSpecification.__norm_rel(rel_path)
		return rel.endswith('.py') and TestPolicyInvariantSpecification.__SELF_PATH != rel and (not rel.startswith('tests/'))