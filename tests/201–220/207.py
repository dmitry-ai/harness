# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.ArchReportContract import ARCH_ATOMICITY_CHECK_FIELDS
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.MicroBugfixTier0Specification import MicroBugfixTier0Specification
from Df.Harness.Arch.MutationSurfaceAuditor import MutationSurfaceAuditor
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.ReviewContextEnricher import ReviewContextEnricher
from Df.Harness.Arch.ReviewInputProjector import ReviewInputProjector
from Df.Harness.Arch.ReviewLedgerWriter import ReviewLedgerWriter
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from Df.Harness.Cli.AtomicityAuditCli import AtomicityAuditCli
from Df.Harness.lib import cli_registry_defs as crd
import argparse
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Add lazy atomicity-audit CLI via AtomicityAuditCli": https://github.com/dmitry-ai/harness/issues/1482
class T207(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t207_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(frozenset({'atomicity-audit'}), crd.ATOMICITY_COMMANDS)
		saved_reg, saved_loaded = (dict(crd.REGISTRY), set(crd._LOADED_GROUPS))
		try:
			crd.REGISTRY.clear()
			crd._LOADED_GROUPS.clear()
			crd.dfh_ensure_builtin_plugins(target_cmd='atomicity-audit')
			self.assertEqual({'atomicity'}, set(crd._LOADED_GROUPS))
			self.assertIn('atomicity-audit', crd.REGISTRY)
			self.assertNotIn('idea-audit', crd.REGISTRY)
			parser = argparse.ArgumentParser()
			self.assertTrue(crd.dfh_add_registered_parsers(parser.add_subparsers(dest='cmd'), target_cmd='atomicity-audit'))
			parsed = parser.parse_args(['atomicity-audit', str(self._TMP), '--format', 'text'])
			self.assertEqual(([self._TMP], 'text'), (parsed.repos, parsed.format))
		finally:
			crd.REGISTRY.clear()
			crd.REGISTRY.update(saved_reg)
			crd._LOADED_GROUPS.clear()
			crd._LOADED_GROUPS.update(saved_loaded)
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok_repo, bad_repo, no_git = (self._TMP / 'ok', self._TMP / 'bad', self._TMP / 'nogit')
		(ok_repo / '.git').mkdir(parents=True, exist_ok=True)
		(ok_repo / 'clean.py').write_text('def ok():\n\treturn 1\n', encoding='utf-8', newline='\n')
		(bad_repo / '.git').mkdir(parents=True, exist_ok=True)
		(bad_repo / 'state').mkdir(parents=True, exist_ok=True)
		(bad_repo / 'bad.py').write_text("def f(p):\n\tp.write_text('x', encoding='utf-8')\n", encoding='utf-8', newline='\n')
		(bad_repo / 'state/app.lock').write_text('1\n', encoding='utf-8', newline='\n')
		(bad_repo / 'cfg.json').write_bytes(b'\x00')
		no_git.mkdir(parents=True, exist_ok=True)
		ok_cp = SimpleNamespace(returncode=0, stdout='clean.py\x00', stderr='')
		bad_cp = SimpleNamespace(returncode=0, stdout='bad.py\x00state/app.lock\x00cfg.json\x00', stderr='')
		with patch('Df.Harness.Cli.AtomicityAuditCli.subprocess.run', side_effect=[ok_cp, bad_cp]):
			r_ok = AtomicityAuditCli.exec_cli(SimpleNamespace(repos=[ok_repo], format='json'))
			r_bad = AtomicityAuditCli.exec_cli(SimpleNamespace(repos=[bad_repo, no_git, self._TMP / 'missing'], format='json'))
		self.assertTrue(r_ok['valid'] and 0 == r_ok['violation_count'])
		self.assertTrue((not r_bad['valid']) and 3 <= r_bad['violation_count'])
		self.assertTrue(bool(r_bad['repos'][1].get('error')) and bool(r_bad['repos'][2].get('error')))
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._TMP / 't3'
		(repo / '.git').mkdir(parents=True, exist_ok=True)
		(repo / 'bad.py').write_text("def f(p):\n\tp.write_text('x', encoding='utf-8')\n", encoding='utf-8', newline='\n')
		cp = SimpleNamespace(returncode=0, stdout='bad.py\x00', stderr='')
		with patch('Df.Harness.Cli.AtomicityAuditCli.subprocess.run', return_value=cp) as m_run:
			res = AtomicityAuditCli.exec_cli(SimpleNamespace(repos=[repo], format='text'))
		cmd = m_run.call_args.args[0]
		self.assertTrue('--no-optional-locks' in cmd and 'ls-files' in cmd and '-z' in cmd)
		self.assertIsNotNone(m_run.call_args.kwargs.get('stdin'))
		self.assertIsNone(AtomicityAuditCli.format_result(res, SimpleNamespace(format='json')))
		txt = AtomicityAuditCli.format_result(res, SimpleNamespace(format='text')) or ''
		self.assertTrue('FAIL' in txt and 'ATOMICITY_DIRECT_WRITE' in txt)
		crd.dfh_ensure_builtin_plugins(target_cmd='atomicity-audit')
		self.assertEqual(2, crd.REGISTRY['atomicity-audit']['exit_code_fn'](res))
		self.assertEqual(0, crd.REGISTRY['atomicity-audit']['exit_code_fn']({'valid': True}))
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		repo = self._TMP / 't4'
		repo.mkdir(parents=True, exist_ok=True)
		(repo / 'mod.py').write_text('\n'.join(('def f(p, dst):', "\tp.write_text('x', encoding='utf-8')", '\tos.replace(p, dst)')) + '\n', encoding='utf-8', newline='\n')
		with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=[]):
			extras = ReviewContextEnricher.collect_extras('code_diff', repo, ['mod.py'])
		merged = PrePrepareStaticGate.artifact_extras('code_diff', extras)
		self.assertEqual(2, len(merged['mutation_and_resource_surface']))
		pkg = {**merged, 'ast_manifest': {'mod.py': {}}, 'delta_verify_context': {'changed_modules_since_base': ['other.py'], 'round1_findings': []}}
		compact = ReviewInputProjector.project(repo, pkg, full=False)
		full_proj = ReviewInputProjector.project(repo, pkg, full=True)
		self.assertEqual(2, len(compact['mutation_and_resource_surface']))
		self.assertEqual(list(ARCH_ATOMICITY_CHECK_FIELDS), compact['atomicity_checks_contract']['fields'])
		self.assertTrue(compact['atomicity_checks_contract']['required'] and full_proj['atomicity_checks_contract']['required'])
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		val = ReviewValidator()
		pkg = {'mutation_and_resource_surface': [{'file': 'mod.py', 'kind': 'file_write', 'line': 2}, {'file': 'mod.py', 'kind': 'file_replace', 'line': 3}]}
		base_v = self._arch_verdict('approved')
		self.assertEqual([], val.validate(base_v, None))
		self.assertEqual([], val.validate(base_v, {'mutation_and_resource_surface': []}))
		self.assertTrue(any(('atomicity_checks is required' in e for e in val.validate(base_v, pkg))))
		one_chk = {'durability_fsync': True, 'evidence': 'Uses AtomicWriter', 'failure_rollback': True, 'file': 'mod.py', 'line': 2, 'resource_cleanup': True}
		self.assertTrue(any(('mod.py:3' in e for e in val.validate({**base_v, 'atomicity_checks': [one_chk]}, pkg))))
		bad_chk = {**one_chk, 'durability_fsync': False, 'line': 3}
		self.assertTrue(any(('unverified durability_fsync' in e for e in val.validate({**base_v, 'atomicity_checks': [one_chk, bad_chk]}, pkg))))
		ok_chks = [one_chk, {**one_chk, 'line': 3}]
		self.assertEqual([], val.validate({**base_v, 'atomicity_checks': ok_chks}, pkg))
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		val = ReviewValidator()
		pkg = {'mutation_and_resource_surface': [{'file': 'mod.py', 'kind': 'file_write', 'line': 2}]}
		ok_chk = {'durability_fsync': True, 'evidence': 'Verified', 'failure_rollback': True, 'file': 'mod.py', 'line': 2, 'resource_cleanup': True}
		self.assertTrue(any(('duplicates mod.py:2' in e for e in val.validate({**self._arch_verdict('approved'), 'atomicity_checks': [ok_chk, ok_chk]}, pkg))))
		self.assertTrue(any(('must be a JSON list' in e for e in val.validate({**self._arch_verdict('approved'), 'atomicity_checks': 'bad'}, pkg))))
		self.assertTrue(any(('must be boolean' in e for e in val.validate({**self._arch_verdict('approved'), 'atomicity_checks': [{**ok_chk, 'resource_cleanup': 'yes'}]}, pkg))))
		nc = self._arch_verdict('needs_changes', [{'description': 'Missing fsync', 'id': 'F1', 'rule_id': 'arch-2:atomicity_or_resource_leak', 'severity': 'significant', 'status': 'open', 'symbol': 'f', 'target': 'mod.py', 'violation_class': 'atomicity_or_resource_leak'}])
		self.assertEqual([], val.validate(nc, pkg))
		self.assertEqual([], val.validate({**nc, 'atomicity_checks': [{**ok_chk, 'durability_fsync': False}]}, pkg))
		self.assertEqual([], MutationSurfaceAuditor.extract(None, ['mod.py']))
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertIn('arch-2:atomicity_or_resource_leak', ScopedBoundaryRulingSpecification.NEVER_WAIVABLE_RULE_IDS)
		self.assertIn('atomicity_or_resource_leak', ScopedBoundaryRulingSpecification.NEVER_WAIVABLE_CLASSES)
		repo = self._TMP / 't7'
		repo.mkdir(parents=True, exist_ok=True)
		(repo / 'mod.py').write_text('\n'.join(('def f(p, dst):', "\tp.write_text('x', encoding='utf-8')  # ATOMICITY-OK: temp", '\tos.replace(p, dst)')) + '\n', encoding='utf-8', newline='\n')
		surf = MutationSurfaceAuditor.extract(repo, ['mod.py'])
		proj = ReviewInputProjector.project(repo, {'mutation_and_resource_surface': surf}, full=False)
		self.assertEqual((3, 2), (len(surf), proj['atomicity_checks_contract']['site_count']))
		self.assertNotIn('atomicity_checks_contract', ReviewInputProjector.project(repo, {'mutation_and_resource_surface': [{'file': '', 'line': 0}]}, full=False))
		pkg = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1483', 'mutation_and_resource_surface': [{'file': 'mod.py', 'kind': 'file_write', 'line': 2}], 'subject_kind': 'code_diff', 'subject_sha256': 'a' * 64}
		f1 = {'description': 'Style nit', 'id': 'F1', 'rule_id': 'arch-1:overengineering', 'severity': 'significant', 'status': 'open', 'symbol': 'f', 'target': 'mod.py', 'violation_class': 'overengineering'}
		idx = {'accepted_adr_precedents': {'mod.py|f|overengineering': {'precedent_key': 'mod.py|f|overengineering'}}}
		v_miss = self._arch_verdict('needs_changes', [f1])
		v_bad = {**v_miss, 'atomicity_checks': [{'durability_fsync': False, 'evidence': 'No fsync', 'failure_rollback': True, 'file': 'mod.py', 'line': 2, 'resource_cleanup': True}]}
		v_ok = {**v_miss, 'atomicity_checks': [{'durability_fsync': True, 'evidence': 'AtomicWriter', 'failure_rollback': True, 'file': 'mod.py', 'line': 2, 'resource_cleanup': True}]}
		self.assertEqual(('needs_changes', 'needs_changes', 'approved'), tuple((ReviewLedgerWriter._ReviewLedgerWriter__evaluate_round2_scope(idx, pkg, v)[0] for v in (v_miss, v_bad, v_ok))))
	# 2026-12-31
	# "Attach direct Xref callers and callees context in ReviewContextEnricher":
	# https://github.com/dmitry-ai/harness/issues/1588
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		repo = self._TMP / 't8'
		repo.mkdir(parents=True, exist_ok=True)
		(repo / 'mod.py').write_text('\n'.join(('# @used-by :meth:`Caller.run()`', '# @used-by tests/1–20/1.py::T1::t1', '# @uses :func:`Dep.helper()`', 'def f():', '\treturn 1')) + '\n', encoding='utf-8', newline='\n')
		many_lines = [f'# @used-by :func:`m{i:02d}()`' for i in range(30)] + ['def g():', '\treturn 2']
		(repo / 'many.py').write_text('\n'.join(many_lines) + '\n', encoding='utf-8', newline='\n')
		with patch.object(ReviewContextEnricher, 'dirty_test_files', return_value=[]):
			extras = ReviewContextEnricher.collect_extras('code_diff', repo, ['mod.py', 'many.py'])
		merged = PrePrepareStaticGate.artifact_extras('code_diff', extras)
		ctx = {it['path']: it for it in merged['xref_context']}
		self.assertEqual([':meth:`Caller.run()`', 'tests/1–20/1.py::T1::t1'], ctx['mod.py']['callers'])
		self.assertEqual([':func:`Dep.helper()`'], ctx['mod.py']['callees'])
		self.assertEqual(ReviewContextEnricher.MAX_XREF_REFS, len(ctx['many.py']['callers']))
		self.assertTrue(ctx['many.py']['truncated'])
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		repo = self._TMP / 't9'
		(repo / 'scripts').mkdir(parents=True, exist_ok=True)
		(repo / 'tests/1–20').mkdir(parents=True, exist_ok=True)
		old_a, new_a = ('def f(x):\n\treturn x\n', 'def f(x):\n\treturn x + 1\n')
		old_b, new_b = ('def g(y):\n\treturn y\n', 'def g(y):\n\treturn y + 2\n')
		(repo / 'scripts/a.py').write_text(new_a, encoding='utf-8', newline='\n')
		(repo / 'scripts/b.py').write_text(new_b, encoding='utf-8', newline='\n')
		(repo / 'tests/1–20/1.py').write_text('def t1():\n\tassert True\n', encoding='utf-8', newline='\n')
		heads = {'scripts/a.py': old_a, 'scripts/b.py': old_b}
		with patch('Df.Harness.Arch.Enforcement._git_head_text', side_effect=lambda _r, rel: heads.get(rel)), patch('Df.Harness.Arch.MicroBugfixTier0Specification._git_head_text', side_effect=lambda _r, rel: heads.get(rel)), patch('Df.Harness.Gate.StagedGates.StagedGates.verify_per_file', return_value=[]):
			self.assertEqual([], Enforcement().verify_staged(repo, ['scripts/a.py', 'scripts/b.py', 'tests/1–20/1.py'], use_index=False, strict=True))
			self.assertTrue(bool(Enforcement().verify_staged(repo, ['scripts/a.py', 'scripts/b.py'], use_index=False, strict=True)))
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		repo, staged = (self._TMP / 't10', ['scripts/a.py', 'tests/1–20/1.py'])
		(repo / 'scripts').mkdir(parents=True, exist_ok=True)
		(repo / 'scripts/a.py').write_text('def f(x):\n\treturn x + 1\n', encoding='utf-8', newline='\n')
		base_e = {'rel': 'scripts/a.py', 'trig': {'added_classes': [], 'added_cross_imports': [], 'added_sloc': 1, 'reasons': ['multi_file_production_change:2'], 'regression_escalated': False, 'triggered': True}}
		with patch('Df.Harness.Arch.MicroBugfixTier0Specification._git_head_text', return_value='def f(x):\n\treturn x\n'), patch('Df.Harness.Gate.StagedGates.StagedGates.verify_per_file', return_value=[]):
			self.assertTrue(MicroBugfixTier0Specification.is_satisfied(repo, [base_e], staged, use_index=False))
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [{**base_e, 'trig': {**base_e['trig'], 'added_classes': ['NewCls']}}], staged, use_index=False))
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [{**base_e, 'trig': {**base_e['trig'], 'added_cross_imports': ['Df.X']}}], staged, use_index=False))
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [{**base_e, 'trig': {**base_e['trig'], 'regression_escalated': True}}], staged, use_index=False))
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [{**base_e, 'rel': 'scripts/Df/Harness/Cli/X.py'}], ['scripts/Df/Harness/Cli/X.py', 'tests/1–20/1.py'], use_index=False))
		(repo / 'scripts/a.py').write_text('\n'.join((f'x{i} = {i}' for i in range(45))) + '\n', encoding='utf-8', newline='\n')
		with patch('Df.Harness.Arch.MicroBugfixTier0Specification._git_head_text', return_value='x = 0\n'), patch('Df.Harness.Gate.StagedGates.StagedGates.verify_per_file', return_value=[]):
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [base_e], staged, use_index=False))
		(repo / 'scripts/a.py').write_text("def f(p):\n\tp.write_text('x', encoding='utf-8')\n", encoding='utf-8', newline='\n')
		with patch('Df.Harness.Arch.MicroBugfixTier0Specification._git_head_text', return_value='def f(p):\n\treturn p\n'), patch('Df.Harness.Gate.StagedGates.StagedGates.verify_per_file', return_value=[]):
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [base_e], staged, use_index=False))
		(repo / 'scripts/a.py').write_text('def f(x):\n\treturn x + 1\n', encoding='utf-8', newline='\n')
		with patch('Df.Harness.Arch.MicroBugfixTier0Specification._git_head_text', return_value='def f(x):\n\treturn x\n'), patch('Df.Harness.Gate.StagedGates.StagedGates.verify_per_file', return_value=['CODE-1: fail']):
			self.assertFalse(MicroBugfixTier0Specification.is_satisfied(repo, [base_e], staged, use_index=False))
	# 2026-12-31
	# "Enforce MutationSurfaceAuditor atomicity_checks in arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1483
	# @used-by :meth:`T207.t5()`
	# @used-by :meth:`T207.t6()`
	# @used-by :meth:`T207.t7()`
	@staticmethod
	def _arch_verdict(result: str, findings: list[dict] | None=None) -> dict:
		return {'findings': findings if None is not findings else [], 'package': 'pkg.json', 'package_sha256': 'a' * 64, 'pattern_checks': [{'category': 'Architectural', 'evidence': 'Verified', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Pipes and Filters'}], 'result': result, 'review_mode': 'falsifier', 'schema_version': 1, 'summary': 'Checked'}