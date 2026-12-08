# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Decompose DesignProxyEvaluator and ConvergenceLedger for CODE-4 headroom": https://github.com/dmitry-ai/harness/issues/615
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '44444444-4444-4444-8444-444444444444'
_PARENT = 'https://github.com/dmitry-ai/harness/issues/614'
_CHILD = 'https://github.com/dmitry-ai/harness/issues/615'
_DRAFT = 'https://github.com/dmitry-ai/harness/issues/610'
class ArchEvaluatorAndLedgerDecompositionTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_design_issue_scope_resolver_extracts_resolves_and_filters_turns(self) -> None:
		from Df.Harness.Arch.DesignIssueScopeResolver import DesignIssueScopeResolver
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		base_txt = f'# {_PARENT}\nclass A:\n\tpass\n'
		new_txt = f'# {_PARENT}\n# {_CHILD}\nclass A:\n\tpass\n'
		self.assertEqual([_CHILD], DesignIssueScopeResolver.extract_added_issue_urls(base_txt, new_txt))
		self.assertEqual([_CHILD], DesignProxyEvaluator.extract_added_issue_urls(base_txt, new_txt))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'issue-614.json').write_text(json.dumps({'number': 614, 'state': 'open'}), encoding='utf-8')
			(ev_dir / 'issue-615.json').write_text(json.dumps({'number': 615, 'state': 'open', 'parent_number': 614}), encoding='utf-8')
			self.assertEqual(_PARENT, DesignIssueScopeResolver.resolve_parent_issue_url(_CHILD, [root], None))
			self.assertEqual(_PARENT, DesignProxyEvaluator.resolve_parent_issue_url(_CHILD, [root], None))
			self.assertEqual({_CHILD.lower(), _PARENT.lower()}, DesignIssueScopeResolver.scoped_urls([_CHILD], [root], None))
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			payload = {'status': 'open', 'conversation_id': _CID, 'github_issues': {'a': {'url': _CHILD, 'mode': 'active'}, 'b': {'url': _DRAFT, 'mode': 'design_draft'}, 'c': {'url': _PARENT, 'mode': 'triage_only'}}}
			(turns / 'tk1.json').write_text(json.dumps(payload), encoding='utf-8')
			self.assertEqual([_CHILD], DesignIssueScopeResolver.active_turn_issue_urls([root], None, _CID))
	# @used-by :mod:`unittest`
	def test_02_convergence_metrics_evaluator_tracks_baseline_bonus_and_thrash(self) -> None:
		from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
		from Df.Harness.Arch.ConvergenceMetricsEvaluator import ConvergenceMetricsEvaluator
		pkg1 = {'subject_kind': 'code_diff', 'spec_text': 'Spec R1.', 'module_hashes': {'scripts/a.py': 'sha1', 'scripts/b.py': 'sha2'}}
		f1 = [{'id': 'F-1', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'run', 'rule_id': 'other', 'description': 'Fix run.'}]
		entry: dict = {'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'effective_rounds': 0, 'max_rounds': 2, 'repeat_streak': 0, 'rotation_epoch': 0}
		ConvergenceMetricsEvaluator.update_cycle_baseline(entry, 1, pkg1, 'pkg-1', f1)
		self.assertEqual(['scripts/a.py'], entry['round1_flagged_modules'])
		self.assertEqual(1, len(entry['round1_findings']))
		all_s, active_s, late_only = ConvergenceMetricsEvaluator.split_signatures([{**f1[0], 'canonical_signature': 'a|run|other', 'late_discovery': True}])
		self.assertEqual({'a|run|other'}, all_s)
		self.assertEqual(set(), active_s)
		self.assertTrue(late_only)
		m1 = ConvergenceMetricsEvaluator.compute_metrics(entry, pkg1, 1, '', [{**f1[0], 'canonical_signature': 'a|run|other', 'late_discovery': False}], {'a|run|other'}, {'a|run|other'}, False, pkg1['module_hashes'], set())
		self.assertEqual(1, m1['effective_rounds'])
		self.assertEqual([], m1['thrash_reasons'])
		entry.update({'last_signatures': ['a|run|other'], 'seen_artifact_hashes': m1['seen_hashes'], 'last_norm_text': m1['norm_txt'], 'last_module_hashes': pkg1['module_hashes'], 'effective_rounds': 1})
		pkg2 = {'subject_kind': 'code_diff', 'spec_text': 'Spec R2 revised.', 'module_hashes': {'scripts/a.py': 'sha1b', 'scripts/b.py': 'sha2'}}
		f2 = [{'id': 'F-2', 'violation_class': 'other', 'severity': 'significant', 'status': 'open', 'target': 'scripts/a.py', 'symbol': 'alt', 'rule_id': 'arch-2:contract_mismatch', 'description': 'New in a.', 'canonical_signature': 'a|alt|arch-2:contract_mismatch', 'late_discovery': False}]
		m2 = ConvergenceMetricsEvaluator.compute_metrics(entry, pkg2, 2, 'Spec R1.', f2, {'a|alt|arch-2:contract_mismatch'}, {'a|alt|arch-2:contract_mismatch'}, False, pkg2['module_hashes'], set())
		self.assertEqual(3, m2['max_rounds'])
		self.assertEqual([], m2['thrash_reasons'])
		self.assertEqual(ConvergenceLedger.MAX_ROUNDS, 2)
	# @used-by :mod:`unittest`
	def test_03_design_proxy_evaluator_pre_tool_and_code_entries_parity(self) -> None:
		from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg_dir = root / '\ua616/data/arch-reviews/packages'
			pkg_dir.mkdir(parents=True)
			pkg_rel = '\ua616/data/arch-reviews/packages/design-615.json'
			pkg = {'declared_participants': ['scripts/a.py', 'Alpha'], 'allowed_cross_imports': ['Df.Harness.Arch.Alpha']}
			(root / pkg_rel).write_text(json.dumps(pkg), encoding='utf-8')
			idx = {'approved_subjects': {'s1': {'kind': 'design', 'issue_url': _PARENT, 'package': pkg_rel}}}
			ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			ev_dir.mkdir(parents=True)
			(ev_dir / 'issue-615.json').write_text(json.dumps({'number': 615, 'state': 'open', 'parent_number': 614}), encoding='utf-8')
			ok_entry = {'rel': 'scripts/a.py', 'symbols': {'Alpha'}, 'head_cross_imports': set(), 'new_cross_imports': set()}
			bad_entry = {'rel': 'scripts/other.py', 'symbols': {'Beta'}, 'head_cross_imports': set(), 'new_cross_imports': set()}
			self.assertEqual([], DesignProxyEvaluator.verify_code_entries([ok_entry], idx, [root], repo=root, diff_urls=[_CHILD]))
			self.assertTrue(bool(DesignProxyEvaluator.verify_code_entries([bad_entry], idx, [root], repo=root, diff_urls=[_CHILD])))
			st_ok, err_ok = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/a.py', '', f'# {_CHILD}\nclass Alpha:\n\tpass\n', {'triggered': True}, idx, [root], repo=root, conversation_id=_CID)
			self.assertEqual(('matched', None), (st_ok, err_ok))
			st_bad, err_bad = DesignProxyEvaluator.evaluate_pre_tool_write('scripts/other.py', '', f'# {_CHILD}\nclass Beta:\n\tpass\n', {'triggered': True}, idx, [root], repo=root, conversation_id=_CID)
			self.assertEqual('design_mismatch', st_bad)
			self.assertIsNotNone(err_bad)
if '__main__' == __name__:
	unittest.main()
