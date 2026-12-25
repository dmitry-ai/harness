# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement taxonomic paradigm invariants and executable contract locks": https://github.com/dmitry-ai/harness/issues/581
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import ast
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_ISSUE = 'https://github.com/dmitry-ai/harness/issues/581'
_PARENT = '11111111-1111-4111-8111-111111111111'
_REV_A = '22222222-2222-4222-8222-222222222221'
_REV_B = '22222222-2222-4222-8222-222222222222'
_EN_WINNER_MD = (
	'### M-1. Regex patch (Rejected)\n'
	'- **Pattern:** Interpreter\n'
	'- **Participants:** `scripts/Df/Harness/OldRegex.py` (`OldRegex`)\n'
	'### M-2. Shlex wrapper (Rejected)\n'
	'- **Pattern:** Adapter\n'
	'### M-3. Receipt Ledger (Selected)\n'
	'- **Pattern:** Memento\n'
	'- **Category:** Behavioral\n'
	'- **Intent:** Freeze verified execution receipts.\n'
	'- **Participants:** `scripts/Df/Harness/Receipt/Ledger.py` (`Ledger`)\n'
	'- **Collaboration:** Runner persists Ledger snapshots.\n'
	'- **Consequences:** Eliminates shell regex scraping.\n'
)
_RU_WINNER_MD = (
	'### M-1. \u041f\u0430\u0442\u0447 \u0440\u0435\u0433\u0443\u043b\u044f\u0440\u043a\u0438 (\u041e\u0442\u043a\u043b\u043e\u043d\u0451\u043d)\n'
	'- **\u041f\u0430\u0442\u0442\u0435\u0440\u043d:** Interpreter\n'
	'- **\u0423\u0447\u0430\u0441\u0442\u043d\u0438\u043a\u0438:** `scripts/Df/Harness/RejectedMod.py`\n'
	'### M-2 (\u0426\u0435\u043b\u0435\u0432\u0430\u044f \u0430\u0440\u0445\u0438\u0442\u0435\u043a\u0442\u0443\u0440\u0430). \u041a\u043e\u043d\u0432\u0435\u0439\u0435\u0440\n'
	'- **\u041f\u0430\u0442\u0442\u0435\u0440\u043d:** Pipes and Filters\n'
	'- **\u041a\u0430\u0442\u0435\u0433\u043e\u0440\u0438\u044f:** Architectural\n'
	'- **\u041d\u0430\u0437\u043d\u0430\u0447\u0435\u043d\u0438\u0435:** \u0421\u0432\u044f\u0437\u0430\u0442\u044c \u0444\u0438\u043b\u044c\u0442\u0440\u044b \u0432\u0430\u043b\u0438\u0434\u0430\u0446\u0438\u0438.\n'
	'- **\u0423\u0447\u0430\u0441\u0442\u043d\u0438\u043a\u0438:** `scripts/Df/Harness/Arch/WinnerMod.py` (`WinnerMod`)\n'
	'- **\u0412\u0437\u0430\u0438\u043c\u043e\u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0435:** WinnerMod \u0432\u044b\u043f\u043e\u043b\u043d\u044f\u0435\u0442 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0443.\n'
	'- **\u041f\u043e\u0441\u043b\u0435\u0434\u0441\u0442\u0432\u0438\u044f:** \u041c\u0438\u043d\u0438\u043c\u0430\u043b\u044c\u043d\u044b\u0439 \u0448\u0443\u043c.\n'
)
_VALID_SPEC_TAIL = (
	'## System Invariants\n'
	'- **`source_of_truth_boundary`:** Receipts are written at process exit rather than scraped from transcript strings.\n'
	'- **`external_spec_conformance`:** Verified against collected CPython and PowerShell documentation excerpts in Memento.\n'
	'- **`producer_consumer_roundtrip`:** Builder output is parsed back to identical structured arguments in unit tests.\n'
	'- **`liveness_no_self_lock`:** Non-locking remediation receipts prevent PreToolUse write deadlocks on rejections.\n'
	'- **`runtime_budget`:** not_applicable — runs strictly inside offline CLI preparation outside PreToolUse hot path.\n'
	'## Architecture (Software Design Patterns)\n'
	'- **Pattern:** Specification\n'
	'- **Category:** Behavioral\n'
	'- **Intent:** Enforce orthogonal paradigm classes before auditor dispatch.\n'
	'- **Participants:** `scripts/Df/Harness/Arch/ParadigmInvariantSpecification.py` (`ParadigmInvariantSpecification`)\n'
	'- **Collaboration:** PrePrepareStaticGate invokes ParadigmInvariantSpecification on design packages.\n'
	'- **Consequences:** Rejects degenerate single-class matrices prior to LLM dispatch.\n'
)
# @used-by :meth:`ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
def _invariant_checks(violated: str | None=None) -> list[dict[str, str]]:
	from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
	return [{'invariant': inv, 'status': 'violated' if inv == violated else ('not_applicable' if 'runtime_budget' == inv else 'satisfied'), 'evidence': f'Verified invariant {inv} against frozen design.'} for inv in ParadigmInvariantSpecification.CANONICAL_INVARIANTS]
# @used-by :meth:`ParadigmInvariantsAndContractLocksTests.test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm()`
def _sample_verdict(pkg_rel: str, pkg_sha: str, *, result: str='approved', outcome: str='grounded', findings: list[dict] | None=None, invariant_checks: list[dict] | None=None) -> dict:
	base: dict = {'schema_version': 1, 'review_mode': 'falsifier', 'package': pkg_rel, 'package_sha256': pkg_sha, 'result': result, 'summary': 'Audit summary.', 'pattern_checks': [{'pattern': 'Specification', 'category': 'Behavioral', 'participants_verified': 'grounded' == outcome, 'overengineering_risk': 'low', 'outcome': outcome, 'evidence': 'Checked.'}], 'findings': [] if None is findings else findings}
	if None is not invariant_checks:
		base['invariant_checks'] = invariant_checks
	return base
class ParadigmInvariantsAndContractLocksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_paradigm_matrix_taxonomic_orthogonality_invariants_and_scoped_activation(self) -> None:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
		from Df.Harness.Arch.ReviewStore import ReviewStore
		degen = '## Paradigm Matrix\n- Option A: tweak regex prefix pattern matching\n- Option B: call shlex.split on shell strings\n- Option C: manual str.split tokenizer loop\n' + _VALID_SPEC_TAIL
		res_deg = ParadigmInvariantSpecification.evaluate('design', degen, strict=True)
		self.assertFalse(res_deg['valid'])
		self.assertTrue(any(('DEGENERATE_PARADIGM_MATRIX' in v for v in res_deg['violations'])), res_deg)
		shallow = '## Paradigm Matrix\n- Option A (`event_receipt_ledger`): emit execution receipts\n- Option B (`static_compile_time_verifier`): AST preflight filter\n- Option C (`process_phase_isolation`): clean-room triage split\n## System Invariants\n- `source_of_truth_boundary`: ok\n- `runtime_budget`: not_applicable - short\n'
		res_sh = ParadigmInvariantSpecification.evaluate('design', shallow, strict=True)
		self.assertFalse(res_sh['valid'])
		self.assertTrue(any(('SHALLOW_SYSTEM_INVARIANT' in v for v in res_sh['violations'])), res_sh)
		self.assertTrue(any(('MISSING_SYSTEM_INVARIANT' in v and 'liveness_no_self_lock' in v for v in res_sh['violations'])), res_sh)
		good = '## Paradigm Matrix\n- Option A (`event_receipt_ledger`): emit structured execution receipts\n- Option B (`static_compile_time_verifier`): run AST and Xref preflight checks\n- Option C (`process_phase_isolation`): separate triage from clean synthesis\n' + _VALID_SPEC_TAIL
		res_ok = ParadigmInvariantSpecification.evaluate('design', good, strict=True)
		self.assertTrue(res_ok['valid'], res_ok)
		self.assertEqual(3, len(res_ok['distinct_boundary_classes']))
		ru_good = good.replace('## Paradigm Matrix', '## \u041c\u0430\u0442\u0440\u0438\u0446\u0430 \u043f\u0430\u0440\u0430\u0434\u0438\u0433\u043c').replace('## System Invariants', '## \u0421\u0438\u0441\u0442\u0435\u043c\u043d\u044b\u0435 \u0438\u043d\u0432\u0430\u0440\u0438\u0430\u043d\u0442\u044b')
		self.assertTrue(ParadigmInvariantSpecification.evaluate('design', ru_good, strict=True)['valid'])
		plain_small = '## Architecture\n- **Pattern:** Facade\n- **Category:** Structural\n- **Intent:** Wrap one helper.\n- **Participants:** `scripts/Df/Harness/Arch/One.py` (`One`)\n- **Collaboration:** Calls One.\n- **Consequences:** Compact.\n'
		self.assertFalse(ParadigmInvariantSpecification.evaluate('code_diff', good)['required'])
		non_temp_ws = WT_ROOT / '__synthetic_ws__'
		self.assertFalse(ParadigmInvariantSpecification.evaluate('design', plain_small, workspace_root=non_temp_ws)['required'])
		plain_multi = plain_small.replace('`One`)', '`One`), `scripts/Df/Harness/Arch/Two.py` (`Two`), `scripts/Df/Harness/Arch/Three.py` (`Three`)')
		self.assertTrue(ParadigmInvariantSpecification.evaluate('design', plain_multi, workspace_root=non_temp_ws)['required'])
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			self.assertFalse(ParadigmInvariantSpecification.evaluate('design', plain_multi, workspace_root=proj)['required'])
			self.assertTrue(isinstance(PrePrepareStaticGate.validate('design', spec_text=good, root=proj), dict))
			prep = ReviewStore.prepare_package(proj, _PARENT, kind='design', spec_text=good, issue_url=_ISSUE)
			pkg = json.loads((proj / prep['package']).read_text(encoding='utf-8'))
			self.assertTrue(pkg.get('paradigm_invariants_required'))
			self.assertEqual(3, len((pkg.get('paradigm_matrix') or {}).get('distinct_boundary_classes') or ()))
	# @used-by :mod:`unittest`
	def test_02_review_validator_delta_pinned_audit_and_dispatch_aborter_suboptimal_paradigm(self) -> None:
		from Df.Harness.Arch.DeltaPinnedAudit import DeltaPinnedAudit
		from Df.Harness.Arch.DispatchAborter import DispatchAborter
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.Arch.ReviewStore import ReviewStore
		from Df.Harness.Arch.ReviewValidator import ReviewValidator
		val = ReviewValidator()
		pkg_rel, pkg_sha = ('\ua616/data/arch-reviews/packages/p.json', 'a' * 64)
		self.assertEqual([], val.validate(_sample_verdict(pkg_rel, pkg_sha), {'subject_kind': 'design'}, package_rel=pkg_rel, package_sha256=pkg_sha))
		req_pkg = {'subject_kind': 'design', 'paradigm_invariants_required': True}
		self.assertTrue(any(('invariant_checks' in e for e in val.validate(_sample_verdict(pkg_rel, pkg_sha), req_pkg, package_rel=pkg_rel, package_sha256=pkg_sha))))
		self.assertTrue(any(('missing required canonical invariant' in e for e in val.validate(_sample_verdict(pkg_rel, pkg_sha, invariant_checks=_invariant_checks()[:4]), req_pkg, package_rel=pkg_rel, package_sha256=pkg_sha))))
		self.assertTrue(any(('violated' in e for e in val.validate(_sample_verdict(pkg_rel, pkg_sha, invariant_checks=_invariant_checks('source_of_truth_boundary')), req_pkg, package_rel=pkg_rel, package_sha256=pkg_sha))))
		self.assertEqual([], val.validate(_sample_verdict(pkg_rel, pkg_sha, invariant_checks=_invariant_checks()), req_pkg, package_rel=pkg_rel, package_sha256=pkg_sha))
		sub_f = [{'id': 'F-1', 'violation_class': 'suboptimal_paradigm', 'severity': 'significant', 'status': 'open', 'target': 'design', 'description': 'Scrapes shell text instead of receipt ledger.'}]
		self.assertTrue(bool(val.validate(_sample_verdict(pkg_rel, pkg_sha, result='approved', outcome='suboptimal_paradigm', invariant_checks=_invariant_checks()), req_pkg, package_rel=pkg_rel, package_sha256=pkg_sha)))
		nc_sub = _sample_verdict(pkg_rel, pkg_sha, result='needs_changes', outcome='suboptimal_paradigm', findings=sub_f, invariant_checks=_invariant_checks('source_of_truth_boundary'))
		self.assertEqual([], val.validate(nc_sub, req_pkg, package_rel=pkg_rel, package_sha256=pkg_sha))
		for bad_dv in (nc_sub, _sample_verdict(pkg_rel, pkg_sha, result='needs_changes', outcome='grounded', findings=sub_f), _sample_verdict(pkg_rel, pkg_sha, result='needs_changes', outcome='grounded', findings=[{**sub_f[0], 'violation_class': 'other'}], invariant_checks=_invariant_checks('runtime_budget'))):
			dv = DeltaPinnedAudit.evaluate_delta_verify(bad_dv, pkg_sha)
			self.assertFalse(dv['eligible'])
			self.assertEqual('FULL_AUDIT', dv['mode'])
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			good = '## Paradigm Matrix\n- A (`event_receipt_ledger`): receipts\n- B (`static_compile_time_verifier`): AST\n- C (`process_phase_isolation`): clean synthesis\n' + _VALID_SPEC_TAIL
			prep = ReviewStore.prepare_package(proj, _PARENT, kind='design', spec_text=good, issue_url=_ISSUE)
			ReviewStore.mark_package_dispatched(proj, prep['package'], parent_id=_PARENT)
			valid_nc = json.dumps(_sample_verdict(prep['package'], prep['package_sha256'], result='needs_changes', outcome='suboptimal_paradigm', findings=sub_f, invariant_checks=_invariant_checks('source_of_truth_boundary')))
			log = proj / 'rev.jsonl'
			log.write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {prep['package']}"}), json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': valid_nc}))) + '\n', encoding='utf-8')
			proof = {'surface': 'antigravity-ui', 'agent_name': 'arch-auditor', 'native_log': str(log), 'parent_id': _PARENT, 'reviewer_id': _REV_A, 'final_step': 1, 'final_response': valid_nc}
			with self.assertRaisesRegex(ValueError, 'arch-record-review'):
				DispatchAborter(proj, proof_fn=lambda *_a, **_kw: proof).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_A, reason='Cannot drop valid suboptimal_paradigm rejection')
			missing_inv = json.dumps(_sample_verdict(prep['package'], prep['package_sha256'], result='needs_changes', outcome='suboptimal_paradigm', findings=sub_f))
			log2 = proj / 'rev2.jsonl'
			log2.write_text('\n'.join((json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': f"Audit {prep['package']}"}), json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'content': missing_inv}))) + '\n', encoding='utf-8')
			proof2 = {**proof, 'native_log': str(log2), 'reviewer_id': _REV_B, 'final_response': missing_inv}
			ab = DispatchAborter(proj, proof_fn=lambda *_a, **_kw: proof2).abort(prep['package'], parent_id=_PARENT, reviewer_id=_REV_B, reason='Reviewer omitted required invariant_checks')
			self.assertEqual(ReviewPackageState.ABORTED, ab['state'])
	# @used-by :mod:`unittest`
	def test_03_spec_validator_bilingual_winner_only_gof_and_selected_participants(self) -> None:
		from Df.Harness.Arch.SpecValidator import SpecValidator
		sv = SpecValidator()
		res_en = sv.validate(_EN_WINNER_MD, require_full_fields=True)
		self.assertTrue(res_en['valid'], res_en)
		self.assertEqual(['Memento'], res_en['patterns'])
		self.assertIn('scripts/Df/Harness/Receipt/Ledger.py', res_en['participants'])
		self.assertNotIn('scripts/Df/Harness/OldRegex.py', res_en['participants'])
		res_ru = sv.validate(_RU_WINNER_MD, require_full_fields=True)
		self.assertTrue(res_ru['valid'], res_ru)
		self.assertEqual(['Pipes and Filters'], res_ru['patterns'])
		self.assertNotIn('scripts/Df/Harness/RejectedMod.py', res_ru['participants'])
		matrix_md = '## Paradigm Matrix\n- Option 1:\n  - **Pattern:** Interpreter\n## Architecture (Software Design Patterns)\n- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Check rules.\n- **Participants:** `scripts/Df/Harness/Arch/Spec.py` (`Spec`)\n- **Collaboration:** Spec runs.\n- **Consequences:** Clean.\n'
		self.assertEqual(['Specification'], sv.validate(matrix_md, require_full_fields=True)['patterns'])
		all_rej = '### M-1 (Rejected)\n- **Pattern:** Interpreter\n### M-2 (Rejected)\n- **Pattern:** Adapter\n'
		self.assertFalse(sv.validate(all_rej, require_full_fields=True)['valid'])
		legacy_multi = '- **Pattern:** Strategy\n- **Category:** Behavioral\n- **Intent:** One.\n- **Participants:** `A`\n- **Collaboration:** Calls.\n- **Consequences:** Ok.\n- **Pattern:** Facade\n'
		self.assertFalse(sv.validate(legacy_multi, require_full_fields=True)['valid'])
	# @used-by :mod:`unittest`
	def test_04_executable_contract_locks_roundtrip_subtasks_1_to_4(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.EvidenceMementoHydrator import EvidenceMementoHydrator
		from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
		from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
		from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
		from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
		from Df.Harness.Research.EvidenceQuerier import EvidenceQuerier
		from Df.Harness.Xref.Python.Model import Model
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / '\u2c0f/\u227b/\u2655/\u26ef'
			(repo / '.git').mkdir(parents=True)
			resolved = RepoReceiptSpecification.resolve_default_repo(root, None, kind='design')
			self.assertEqual(repo.resolve(), resolved)
			self.assertEqual(ConvergenceLedger.artifact_key(None, 'design', target_repo=resolved.as_posix()), ConvergenceLedger.artifact_key(None, 'design', target_repo=repo.resolve().as_posix()))
			for idx in range(6):
				p = repo / f'scripts/Df/Harness/Mod/C{idx}.py'
				p.parent.mkdir(parents=True, exist_ok=True)
				p.write_text(f'class C{idx}:\n\tdef run(self, xs: list[int]) -> list[int]:\n\t\txs.append({idx})\n\t\treturn xs\n', encoding='utf-8')
			probe_spec = '- **Pattern:** Memento\n- **Category:** Behavioral\n- **Intent:** Log.\n- **Participants:** `scripts/Df/Harness/Mod/NewLog.py` (`NewLog`)\n- **Collaboration:** Calls `NewLog.append`.\n- **Consequences:** Fast.\n'
			# 2026-12-25 "Remove XREF_METHOD_COLLISION from Tier-0 and route self-hosted Xref worktree gates": https://github.com/dmitry-ai/harness/issues/916
			with patch.object(Model, 'build_repo_index', side_effect=AssertionError('SymbolContractVerifier must not call full build_repo_index')):
				errs_probe = SymbolContractVerifier.verify(repo, probe_spec, kind='design')
			self.assertEqual([], errs_probe)
			mod = repo / 'scripts/Df/Harness/Arch/SampleA.py'
			mod.parent.mkdir(parents=True, exist_ok=True)
			mod.write_text('from Df.Harness.Arch.SampleB import SampleB\nclass SampleA:\n\tpass\n', encoding='utf-8')
			allowed = ImpactManifestBuilder.derive_allowed_cross_imports(repo, ['scripts/Df/Harness/Arch/SampleA.py'], ['scripts/Df/Harness/Arch/SampleC.py'], None)
			self.assertTrue({'Df.Harness.Arch.SampleB', 'Df.Harness.Arch.SampleC'}.issubset(set(allowed)))
			urls = EvidenceMementoHydrator.extract_external_doc_urls('See https://docs.python.org/3/library/shlex.html and `https://ignored.example.org/code`')
			self.assertEqual(['https://docs.python.org/3/library/shlex.html'], urls)
			errs_ext, ex = EvidenceMementoHydrator.hydrate(root, 'See https://docs.python.org/3/library/shlex.html', repo=repo, strict_external_specs=True)
			self.assertEqual([], ex)
			self.assertTrue(any(('UNCOLLECTED_EXTERNAL_SPEC' in e for e in errs_ext)))
			self.assertEqual(0, EvidenceQuerier(root, urls=urls, exact_url_match=True, valid_only=True).query()['observation_count'])
			triage_rec = {'state': 'open', 'body': 'Status: triage_only\n\n## Symptom\nFailed.\n'}
			self.assertTrue(TriageIssuePolicy.is_triage_only_record(triage_rec))
			upgraded_rec = {'state': 'open', 'body': triage_rec['body'] + '\n## Architecture (Software Design Patterns)\n- **Pattern:** Proxy\n'}
			self.assertFalse(TriageIssuePolicy.is_triage_only_record(upgraded_rec))
	# @used-by :mod:`unittest`
	def test_05_executable_lazy_import_layer_and_protocol_contract_locks(self) -> None:
		from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
		from agent_tools import links
		import check_markdown_slop
		arch_dir = SCRIPTS / 'Df/Harness/Arch'
		for pyf in sorted(arch_dir.glob('*.py')):
			tree = ast.parse(pyf.read_text(encoding='utf-8'))
			for node in ast.walk(tree):
				if isinstance(node, ast.ImportFrom) and (node.module or '').startswith('Df.Harness.Gate'):
					self.fail(f'Forbidden Arch->Gate import in {pyf.name}: {node.module}')
		probe = (
			f'import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); '
			'import Df.Harness.Arch.TriggerClassifier, Df.Harness.Arch.Enforcement, Df.Harness.Issue.Linter; '
			"print(json.dumps([m for m in ('Df.Harness.Arch.TriageIssuePolicy', 'Df.Harness.Arch.RegressionGenealogySpecification') if m in sys.modules]))"
		)
		proc = subprocess.run([sys.executable, '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=True)
		self.assertEqual([], json.loads(proc.stdout.strip()))
		proto = WT_ROOT / 'agents/arch-protocol.md'
		proto_txt = proto.read_text(encoding='utf-8')
		self.assertIn('suboptimal_paradigm', proto_txt)
		for inv in ParadigmInvariantSpecification.CANONICAL_INVARIANTS:
			self.assertIn(inv, proto_txt)
		self.assertEqual([], links.validate_file(proto, local_anchors=True, readable_links=True))
		self.assertEqual([], check_markdown_slop.markdown_slop_issues(proto_txt))
		self.assertIn('Paradigm Matrix', (WT_ROOT / 'skills/df-architecture/SKILL.md').read_text(encoding='utf-8'))
		self.assertIn('triage_only', (WT_ROOT / 'skills/df-analysis/SKILL.md').read_text(encoding='utf-8'))
if '__main__' == __name__:
	unittest.main()
