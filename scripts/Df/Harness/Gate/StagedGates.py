# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
# https://github.com/dmitry-ai/harness/issues/1579
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
# 2026-12-27
# "Dispatch staged binary blobs to app GIT_STAGED aspects in StagedGates":
# https://github.com/dmitry-ai/harness/issues/1131
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Core.lib.fs import df_path_suffix
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
# 2026-12-31
# "Route atomicity targets and 0x00 blobs universally in StagedGates":
# https://github.com/dmitry-ai/harness/issues/1476
from Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck import CodeOperationalAtomicityCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
from Df.Harness.Gate.GatePolicyInvariantSpecification import GatePolicyInvariantSpecification
from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.IssueCommentScanner import IssueCommentScanner
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.SingleCodecAstVisitor import SingleCodecAstVisitor
from Df.Harness.Gate.SubprocessHygieneChecker import SubprocessHygieneChecker
from Df.Harness.Gate.TurnBeginCommandSpecification import TurnBeginCommandSpecification
# 2027-01-02
# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1682
from Df.Harness.Gate.V3ContourStagedSpecification import V3ContourStagedSpecification
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
from Df.Harness.Git.DiffPlanePuritySpecification import DiffPlanePuritySpecification
# 2026-12-31
# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
# https://github.com/dmitry-ai/harness/issues/1578
from Df.Harness.Git.StagedGateReceiptCache import StagedGateReceiptCache
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools.arch.enforcement import verify_staged_arch_audit
# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
# https://github.com/dmitry-ai/harness/issues/1579
import os
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-24 "Route StagedGates per-file checks through GateEngine GIT_STAGED pipeline": https://github.com/dmitry-ai/harness/issues/890
class StagedGates:
	# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
	# https://github.com/dmitry-ai/harness/issues/1579
	PARALLEL_MAX_WORKERS = 4
	PARALLEL_THRESHOLD = 32
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
	# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	__STAGED_AGGREGATE_MAP = {'code.operational_atomicity': 'gate.arch_audit', 'code3.block_comment_continuity': 'gate.issue_comment', 'code3.issue_comment_wrap': 'gate.issue_comment', 'code3.xref_removal_no_comment': 'gate.issue_comment', 'staged.ast_guards': 'gate.command_regex_ban', 'staged.issue_comment': 'gate.issue_comment', 'staged.subprocess_hygiene': 'gate.subprocess_hygiene'}
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.is_satisfied()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_staged_per_file()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.check_modified_tests()`
	# @used-by tests/121–140/130.py::T130::t6
	# @used-by tests/121–140/130.py::T130::t8
	# @used-by tests/201–220/205.py::T205::t11
	# @used-by tests/201–220/205.py::T205::t12
	# @used-by tests/201–220/213.py
	# @used-by tests/201–220/213.py::T213::t11
	# @used-by tests/201–220/213.py::T213::t13
	# @used-by tests/201–220/213.py::T213::t6
	# @used-by tests/21–40/22.py::T22::t3
	# @used-by tests/21–40/22.py::T22::t6
	# @used-by tests/21–40/22.py::T22::t8
	# @used-by tests/21–40/23.py::T23::t7
	# @used-by tests/21–40/37.py::T37::t1
	# @used-by tests/21–40/37.py::T37::t12
	# @used-by tests/241–260/257.py::T257::t6
	# @used-by tests/41–60/45.py::T45::t8
	# @used-by tests/41–60/50.py::T50::t5
	# @used-by tests/41–60/50.py::T50::t7
	# @used-by tests/61–80/79.py::T79::t4
	# @used-by tests/81–100/100.py::T100::t20
	# @used-by tests/81–100/83.py::T83::t10
	# @used-by tests/81–100/83.py::T83::t14
	# @used-by tests/81–100/83.py::T83::t15
	# @used-by tests/81–100/83.py::T83::t6
	def __init__(self, repo_root: Path, staged_paths: list[str], *, use_index: bool=True, policy: TurnAspectPolicy | None=None) -> None:
		self.__repo_root = Path(repo_root).resolve()
		self.__staged_paths = list(staged_paths or ())
		self.__use_index = use_index
		self.__policy = policy
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	# @used-by :meth:`StagedGates.__verify_binary_files()`
	def __binary_engines(self, reg: AspectRegistry, app_specs: tuple) -> tuple[GateEngine | None, GateEngine | None]:
		app_eng: GateEngine | None = None
		if self.__use_index and app_specs:
			app_reg = AspectRegistry()
			for spec in app_specs:
				app_reg.register(spec)
			app_eng = GateEngine(app_reg)
		atom_spec = reg.get(CodeOperationalAtomicityCheck.ASPECT_ID)
		atom_eng: GateEngine | None = None
		if None is not atom_spec:
			atom_reg = AspectRegistry()
			atom_reg.register(atom_spec)
			atom_eng = GateEngine(atom_reg)
		return (app_eng, atom_eng)
	# 2026-12-27
	# "Dispatch staged binary blobs to app GIT_STAGED aspects in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1131
	# @used-by :meth:`StagedGates.__eval_text_items()`
	def __eval_text_file(self, rel: str, text: str, eval_ctx: tuple[GateEngine, bool, TurnAspectPolicy, Mapping[str, str | None] | None]) -> list[str]:
		eng, has_app_ratchet, eff_pol, baselines = eval_ctx
		# 2026-12-31
		# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
		# https://github.com/dmitry-ai/harness/issues/1463
		has_base = None is not baselines and rel in baselines
		base = baselines[rel] if has_base else (Enforcement.git_head_text(self.__repo_root, rel) if (has_app_ratchet or self.__needs_head_baseline(rel)) else None)
		surf = 'code_file' if self.__is_code_style_target(rel) else None
		# 2026-12-30
		# "Enforce canonical technical term casing across all languages":
		# https://github.com/dmitry-ai/harness/issues/1345
		extra = {'git_head_resolver': (lambda r=rel: baselines[r] if has_base else Enforcement.git_head_text(self.__repo_root, r))} if None is base and self.__is_code_style_target(rel) else None
		tgt, ctx = StageAdapter.for_git_staged(rel, text, baseline_text=base, repo_root=str(self.__repo_root), surface=surf, extra=extra, policy=eff_pol)
		return [v.message for v in eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations']]
	# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
	# https://github.com/dmitry-ai/harness/issues/1579
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __eval_text_items(self, text_items: list[tuple[str, str]], eval_ctx: tuple[GateEngine, bool, TurnAspectPolicy, Mapping[str, str | None] | None]) -> list[str]:
		violations: list[str] = []
		if StagedGates.PARALLEL_THRESHOLD > len(text_items):
			for rel, text in text_items:
				violations.extend(self.__eval_text_file(rel, text, eval_ctx))
		else:
			workers = min(StagedGates.PARALLEL_MAX_WORKERS, max(1, os.cpu_count() or 1))
			with ThreadPoolExecutor(max_workers=workers) as pool:
				for item_errs in pool.map(lambda it: self.__eval_text_file(it[0], it[1], eval_ctx), text_items):
					violations.extend(item_errs)
		return violations
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __normalized_paths(self) -> list[str]:
		out: list[str] = []
		for raw in self.__staged_paths:
			rel = self.norm_rel(raw)
			if rel and (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/'))):
				out.append(rel)
		return list(dict.fromkeys(out))
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	# @used-by :meth:`StagedGates.__verify_binary_files()`
	def __read_binary_pair_map(self, bin_rels: list[str]) -> dict[str, tuple[bytes | None, bytes | None]]:
		if self.__use_index:
			specs = [spec for rel in bin_rels for spec in (f':{rel}', f'HEAD:{rel}')]
			blobs = GitBatchBlobReader.read_batch_bytes(self.__repo_root, specs)
			r = {rel: (blobs.get(f':{rel}'), blobs.get(f'HEAD:{rel}')) for rel in bin_rels}
		else:
			disk = {rel: fp.read_bytes() for rel in bin_rels if (fp := self.__repo_root / rel).is_file()}
			heads = GitBatchBlobReader.read_batch_bytes(self.__repo_root, [f'HEAD:{rel}' for rel in disk]) if disk else {}
			r = {rel: (raw, heads.get(f'HEAD:{rel}')) for rel, raw in disk.items()}
		return r
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __read_staged_text(self, rel: str) -> str | None:
		if self.__use_index:
			r = Enforcement.git_index_text(self.__repo_root, rel)
		else:
			# 2026-12-31
			# "Route atomicity targets and 0x00 blobs universally in StagedGates":
			# https://github.com/dmitry-ai/harness/issues/1476
			fp = self.__repo_root / rel
			raw = fp.read_bytes() if fp.is_file() else None
			r = raw.decode('utf-8', errors='replace') if None is not raw and b'\x00' not in raw else None
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`StagedGates.verify()`
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __resolve_staged_policy(self) -> TurnAspectPolicy:
		return self.__policy if None is not self.__policy else StageAdapter.resolve_live_policy(self.__repo_root)
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __staged_registry(self) -> tuple[AspectRegistry, tuple]:
		base = AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS)
		app_ids = AppRegistry.active_app_ids_for_repo(self.__repo_root)
		app_specs = tuple((s for s in AppRegistry.aspect_specs_for_apps(app_ids) if Stage.GIT_STAGED in s.stages)) if app_ids else ()
		if not app_specs:
			r: tuple[AspectRegistry, tuple] = (base, ())
		else:
			merged = AspectRegistry()
			for spec in (*base.all_specs(), *app_specs):
				merged.register(spec)
			r = (merged, app_specs)
		return r
	# 2026-12-27
	# "Dispatch staged binary blobs to app GIT_STAGED aspects in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1131
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	# @used-by :meth:`StagedGates.verify_per_file()`
	def __verify_binary_files(self, bin_rels: list[str], reg: AspectRegistry, app_specs: tuple, eff_pol: TurnAspectPolicy) -> list[str]:
		out: list[str] = []
		app_eng, atom_eng = self.__binary_engines(reg, app_specs)
		eff_rels = self.__filter_binary_rels(bin_rels, app_eng, atom_eng)
		if eff_rels:
			repo_str = str(self.__repo_root)
			for rel, (raw_b, base_b) in self.__read_binary_pair_map(eff_rels).items():
				if None is raw_b:
					continue
				surf = 'code_file' if self.__is_code_style_target(rel) else None
				tgt, ctx = StageAdapter.for_git_staged(rel, '', baseline_text=None, repo_root=repo_str, surface=surf, extra={'baseline_bytes': base_b, 'raw_bytes': raw_b}, policy=eff_pol)
				if None is not app_eng:
					out.extend((v.message for v in app_eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations']))
				if None is not atom_eng and CodeOperationalAtomicityCheck.is_target_rel(rel):
					out.extend((v.message for v in atom_eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations']))
		return out
	# 2026-12-31
	# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
	# https://github.com/dmitry-ai/harness/issues/1578
	# @used-by :meth:`StagedGates.verify()`
	def __verify_per_file_cached(self, pol: TurnAspectPolicy) -> list[str]:
		fp = StagedGateReceiptCache.compute_fingerprint(self.__repo_root, 'staged_per_file', self.__staged_paths, pol.policy_sha256) if self.__use_index else None
		if StagedGateReceiptCache.has_valid_receipt(self.__repo_root, fp):
			r: list[str] = []
		else:
			r = self.verify_per_file(policy=pol)
			if not r:
				StagedGateReceiptCache.record_pass(self.__repo_root, fp)
		return r
	# @used-by :func:`agent_tools.staged_gates.verify_staged_extra_gates()`
	# @used-by tests/201–220/213.py::T213::t11
	# @used-by tests/21–40/22.py::T22::t3
	# @used-by tests/21–40/22.py::T22::t6
	# @used-by tests/21–40/22.py::T22::t8
	# @used-by tests/21–40/23.py::T23::t7
	# @used-by tests/21–40/37.py::T37::t1
	# @used-by tests/241–260/257.py::T257::t6
	# @used-by tests/41–60/50.py::T50::t5
	# @used-by tests/41–60/50.py::T50::t7
	# @used-by tests/61–80/79.py::T79::t4
	def verify(self) -> list[str]:
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		pol = self.__resolve_staged_policy()
		# 2026-12-31
		# "Add StagedGateReceiptCache for deterministic per-file pre-commit checks":
		# https://github.com/dmitry-ai/harness/issues/1578
		violations = self.__verify_per_file_cached(pol)
		if not GateEnforcementPolicy.allows_staged_gate('rules_audit', pol):
			violations.extend(RulesAuditor.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
		if not GateEnforcementPolicy.allows_staged_gate('rules_semantic_ratchet', pol, surface='rule_file'):
			violations.extend(RulesAuditor.verify_staged_semantic_ratchet(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		if not GateEnforcementPolicy.allows_staged_gate('repo_link', pol):
			violations.extend(RepoLinkGate().verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		if not GateEnforcementPolicy.allows_staged_gate('xref', pol):
			violations.extend(XrefStagedGate(self.__repo_root, self.__staged_paths, use_index=self.__use_index).verify())
		if not GateEnforcementPolicy.allows_staged_gate('arch_audit', pol):
			violations.extend(verify_staged_arch_audit(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
		if not GateEnforcementPolicy.allows_staged_gate('diff_plane_purity', pol):
			violations.extend(DiffPlanePuritySpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		# 2027-01-02
		# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
		# https://github.com/dmitry-ai/harness/issues/1682
		if not pol.is_unrestricted_cli():
			violations.extend(V3ContourStagedSpecification.verify_staged(self.__repo_root, self.__staged_paths, use_index=self.__use_index))
		return violations
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`Df.Harness.Arch.MicroBugfixTier0Specification.MicroBugfixTier0Specification.is_satisfied()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_staged_per_file()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.check_modified_tests()`
	# @used-by :meth:`StagedGates.__verify_per_file_cached()`
	# @used-by tests/121–140/130.py::T130::t6
	# @used-by tests/121–140/130.py::T130::t8
	# @used-by tests/201–220/205.py::T205::t11
	# @used-by tests/201–220/205.py::T205::t12
	# @used-by tests/201–220/213.py
	# @used-by tests/201–220/213.py::T213::t13
	# @used-by tests/201–220/213.py::T213::t6
	# @used-by tests/21–40/37.py::T37::t12
	# @used-by tests/41–60/45.py::T45::t8
	# @used-by tests/81–100/100.py::T100::t20
	# @used-by tests/81–100/83.py::T83::t10
	# @used-by tests/81–100/83.py::T83::t14
	# @used-by tests/81–100/83.py::T83::t15
	# @used-by tests/81–100/83.py::T83::t6
	def verify_per_file(self, *, policy: TurnAspectPolicy | None=None, baseline_texts: Mapping[str, str | None] | None=None) -> list[str]:
		reg, app_specs = self.__staged_registry()
		eng, has_app = (GateEngine(reg), bool(app_specs))
		# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
		raw_pol = policy if None is not policy else self.__resolve_staged_policy()
		eff_pol = self.__expand_aggregate_policy(raw_pol, reg, app_specs)
		# 2026-12-31
		# "Add test-file Tier-0 checks and exemplar enrichment to arch-prepare":
		# https://github.com/dmitry-ai/harness/issues/1463
		eval_ctx = (eng, any((bool(s.ratchet_legacy) for s in app_specs)), eff_pol, baseline_texts)
		# 2026-12-27
		# "Dispatch staged binary blobs to app GIT_STAGED aspects in StagedGates":
		# https://github.com/dmitry-ai/harness/issues/1131
		# 2026-12-31 "Parallelize StagedGates.verify_per_file for large commits":
		# https://github.com/dmitry-ai/harness/issues/1579
		text_items, bin_rels = ([], [])
		for rel in self.__normalized_paths():
			if (not has_app) and (not self.__is_per_file_target(rel)):
				continue
			text = self.__read_staged_text(rel)
			if None is not text:
				text_items.append((rel, text))
			else:
				bin_rels.append(rel)
		violations = self.__eval_text_items(text_items, eval_ctx)
		# 2026-12-31
		# "Route atomicity targets and 0x00 blobs universally in StagedGates":
		# https://github.com/dmitry-ai/harness/issues/1476
		violations.extend(self.__verify_binary_files(bin_rels, reg, app_specs, eff_pol))
		return violations
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`StagedGates.__expand_aggregate_policy()`
	@classmethod
	def __aggregate_gate_for(cls, aspect_id: str, app_ids: frozenset[str]) -> str:
		# 2026-12-27 "Comment wrap and continuity": https://github.com/dmitry-ai/harness/issues/1059
		if aspect_id in app_ids:
			r = 'gate.app_aspects'
		elif aspect_id in cls.__STAGED_AGGREGATE_MAP:
			r = cls.__STAGED_AGGREGATE_MAP[aspect_id]
		elif aspect_id.startswith(('code1.', 'code2.', 'code3.', 'code4.')):
			r = 'gate.code_style'
		else:
			r = ''
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into staged and completion gates": https://github.com/dmitry-ai/harness/issues/984
	# @used-by :meth:`StagedGates.verify_per_file()`
	@classmethod
	def __expand_aggregate_policy(cls, policy: TurnAspectPolicy, reg: AspectRegistry, app_specs: tuple) -> TurnAspectPolicy:
		if policy.is_unrestricted() or (not policy.grants):
			r = policy
		else:
			app_ids = frozenset((s.id for s in app_specs))
			eff_grants = dict(policy.grants)
			changed = False
			for spec in reg.all_specs():
				agg = cls.__aggregate_gate_for(spec.id, app_ids)
				if agg and agg in policy.grants:
					eff_grants[spec.id] = eff_grants.get(spec.id, frozenset()) | policy.grants[agg]
					changed = True
			r = TurnAspectPolicy(grants=eff_grants, restrictions=policy.restrictions, presets=policy.presets, policy_sha256=policy.policy_sha256, policy_verification_required=policy.policy_verification_required, pending_retry=policy.pending_retry) if changed else policy
		return r
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	# @used-by :meth:`StagedGates.__verify_binary_files()`
	@staticmethod
	def __filter_binary_rels(bin_rels: list[str], app_eng: GateEngine | None, atom_eng: GateEngine | None) -> list[str]:
		if None is not app_eng:
			r = bin_rels
		elif None is not atom_eng:
			r = [rel for rel in bin_rels if CodeOperationalAtomicityCheck.is_target_rel(rel)]
		else:
			r = []
		return r
	# @used-by :meth:`StagedGates.__eval_text_file()`
	# @used-by :meth:`StagedGates.__is_per_file_target()`
	# @used-by :meth:`StagedGates.__verify_binary_files()`
	@staticmethod
	def __is_code_style_target(rel: str) -> bool:
		return rel.lower().endswith('.py') or NonPyCodeStyleSpecification.is_supported_rel(rel)
	# @used-by :meth:`StagedGates.verify_per_file()`
	@classmethod
	def __is_per_file_target(cls, rel: str) -> bool:
		return cls.__is_code_style_target(rel) or cls.__needs_head_baseline(rel) or cls.__is_spec_target(rel)
	# @used-by :meth:`StagedGates.__is_per_file_target()`
	@staticmethod
	def __is_spec_target(rel: str) -> bool:
		return HookStartupBudgetSpecification.is_target(rel) or HookManifestOverlapSpecification.is_target(rel) or TurnBeginCommandSpecification.is_target(rel) or CommandRegexBanSpecification.is_target(rel) or SingleCodecAstVisitor.is_target(rel) or GatePolicyInvariantSpecification.is_target(rel)
	# @used-by :meth:`StagedGates.__eval_text_file()`
	# @used-by :meth:`StagedGates.__is_per_file_target()`
	@staticmethod
	def __needs_head_baseline(rel: str) -> bool:
		# 2026-12-29 "Xref-removal no-comment": https://github.com/dmitry-ai/harness/issues/1211
		from Df.Harness.Aspect.Checks.Code3XrefRemovalNoCommentCheck import Code3XrefRemovalNoCommentCheck
		# 2026-12-31
		# "Route atomicity targets and 0x00 blobs universally in StagedGates":
		# https://github.com/dmitry-ai/harness/issues/1476
		return rel.lower().endswith('.py') or SubprocessHygieneChecker.is_target(rel) or df_path_suffix(rel) in IssueCommentScanner.SUPPORTED_SUFFIXES or Code3XrefRemovalNoCommentCheck.is_target_rel(rel) or CodeOperationalAtomicityCheck.is_target_rel(rel)
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedAstGuardsCheck.StagedAstGuardsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedGatePolicyCheck.StagedGatePolicyCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedSubprocessHygieneCheck.StagedSubprocessHygieneCheck.evaluate()`
	# @used-by :meth:`StagedGates.__normalized_paths()`
	@staticmethod
	def norm_rel(raw: str | None) -> str:
		rel = str(raw or '').strip().replace('\\', '/')
		while rel.startswith('./') or rel.startswith('/'):
			rel = rel[2:] if rel.startswith('./') else rel[1:]
		return rel