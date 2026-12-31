# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import importlib
import json
import sys
import tempfile
import unittest
_SCRIPTS = str(Path(__file__).resolve().parents[2] / 'scripts')
if _SCRIPTS not in sys.path:
	sys.path.insert(0, _SCRIPTS)
# 2026-12-31
# "Include intermediate parent issue URLs in DesignIssueScopeResolver.scoped_urls":
# https://github.com/dmitry-ai/harness/issues/1521
from Df.Harness.Arch.DesignIssueScopeResolver import DesignIssueScopeResolver
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.DesignlessCodeDiffCapSpecification import DesignlessCodeDiffCapSpecification
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
for _mod in ('Df.Harness.Arch.DesignProxyEvaluator', 'Df.Harness.Arch.Enforcement', 'Df.Harness.Arch.RepoOwnerResolver', 'Df.Harness.Arch.WorktreeAuditPolicy', 'Df.Harness.Aspect.StageAdapter'):
	importlib.import_module(_mod)
# 2026-12-28
# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
# https://github.com/dmitry-ai/harness/issues/1171
class T115(unittest.TestCase):
	_CHILD_URL = 'https://github.com/dmitry-ai/demo-repo/issues/201'
	_PARENT_URL = 'https://github.com/dmitry-ai/demo-repo/issues/200'
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			mods = {'scripts/a.py': {'sha256': '1'}, 'scripts/b.py': {'sha256': '2'}, 'scripts/c.py': {'sha256': '3'}}
			man = {k: {'base_file_sloc': 10, 'diff_sloc': 5, 'file_sloc': 15} for k in mods}
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				errs = DesignlessCodeDiffCapSpecification.evaluate('code_diff', mods, man, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root, 'unified_design': False})
				uni_errs = DesignlessCodeDiffCapSpecification.evaluate('code_diff', mods, man, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root, 'unified_design': True})
			self.assertTrue(any(('DESIGNLESS_CODE_DIFF_CAP_EXCEEDED' in e for e in errs)))
			# 2026-12-30
			# "Fix DesignlessCodeDiffCapSpecification ignoring unified_design flag":
			# https://github.com/dmitry-ai/harness/issues/1400
			# RATCHET-OK: Issue #1400 fixes DesignlessCodeDiffCapSpecification ignoring unified_design=True (permitting up to 8 logical units)
			self.assertEqual([], uni_errs)
			self.assertEqual([], DesignlessCodeDiffCapSpecification.evaluate('design', mods, man, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root}))
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			two = {'scripts/a.py': {'sha256': '1'}, 'scripts/b.py': {'sha256': '2'}, 'tests/101–120/115.py': {'sha256': '3'}}
			small_diff = {'scripts/a.py': {'base_file_sloc': 240, 'diff_sloc': 5, 'file_sloc': 245}, 'scripts/b.py': {'base_file_sloc': 240, 'diff_sloc': 5, 'file_sloc': 245}}
			huge_diff = {'scripts/a.py': {'base_file_sloc': 0, 'diff_sloc': 250, 'file_sloc': 250}, 'scripts/b.py': {'base_file_sloc': 0, 'diff_sloc': 220, 'file_sloc': 220}}
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertEqual([], DesignlessCodeDiffCapSpecification.evaluate('code_diff', two, small_diff, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root}))
				big_errs = DesignlessCodeDiffCapSpecification.evaluate('code_diff', two, huge_diff, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root})
			self.assertTrue(any(('DESIGNLESS_CODE_DIFF_CAP_EXCEEDED' in e for e in big_errs)))
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			mods = {'scripts/a.py': {'sha256': '1'}, 'scripts/b.py': {'sha256': '2'}, 'scripts/c.py': {'sha256': '3'}}
			man = {k: {'base_file_sloc': 0, 'diff_sloc': 10, 'file_sloc': 10} for k in mods}
			waive = TurnAspectPolicy(grants={'gate.arch_audit': frozenset({'code_file'})}, policy_sha256='w1')
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=waive):
				self.assertEqual([], DesignlessCodeDiffCapSpecification.evaluate('code_diff', mods, man, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root}))
			self._seed_design_approval(root, self._PARENT_URL, child_num=201)
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertEqual([], DesignlessCodeDiffCapSpecification.evaluate('code_diff', mods, man, {'issue_url': self._CHILD_URL, 'repo': root, 'root': root}))
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'scripts').mkdir(parents=True)
			for nm in ('a.py', 'b.py', 'c.py'):
				(root / 'scripts' / nm).write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
			mods = {f'scripts/{nm}': {'sha256': nm} for nm in ('a.py', 'b.py', 'c.py')}
			fake_chk = {'ast_manifest': {k: {'base_file_sloc': 0, 'diff_sloc': 2, 'file_sloc': 2} for k in mods}, 'impact_manifest': {'targets': list(mods)}, 'paradigm': {'required': False}, 'valid': True, 'violations': []}
			with patch.object(PrePrepareStaticGate, 'check', return_value=fake_chk), patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				with self.assertRaises(ValueError) as ctx:
					PrePrepareStaticGate.prepare_artifacts('code_diff', spec_text=None, response_text=None, repo=root, modules=mods, root=root, ledger_entry={'issue_url': self._CHILD_URL})
				self.assertIn('DESIGNLESS_CODE_DIFF_CAP_EXCEEDED', str(ctx.exception))
				self._seed_design_approval(root, self._CHILD_URL)
				art = PrePrepareStaticGate.prepare_artifacts('code_diff', spec_text=None, response_text=None, repo=root, modules=mods, root=root, ledger_entry={'issue_url': self._CHILD_URL})
				self.assertEqual(sorted(mods), sorted(art['ast_manifest']))
	# 2026-12-30
	# "Strip trailing empty parentheses in DesignProxyEvaluator.__symbol_matches":
	# https://github.com/dmitry-ai/harness/issues/1334
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertTrue(DesignProxyEvaluator._DesignProxyEvaluator__symbol_matches('CdpSession.enable_events()', {'CdpSession', 'enable_events'}))
		self.assertTrue(DesignProxyEvaluator._DesignProxyEvaluator__symbol_matches('helper()', {'helper'}))
		self.assertFalse(DesignProxyEvaluator._DesignProxyEvaluator__symbol_matches('CdpSession.missing()', {'CdpSession', 'enable_events'}))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg_dir = root / 'ꘖ/data/arch-reviews/packages'
			pkg_dir.mkdir(parents=True)
			(pkg_dir / 'd.json').write_text(json.dumps({'declared_participants': ['scripts/a/CdpSession.py', 'CdpSession.enable_events()'], 'spec_text': '- Participants: `CdpSession.enable_events()` in `scripts/a/CdpSession.py`'}), encoding='utf-8')
			idx = {'approved_subjects': {'s1': {'issue_url': self._CHILD_URL, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/d.json'}}}
			errs = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/CdpSession.py', 'symbols': {'CdpSession', 'enable_events'}, 'top_classes': {'CdpSession'}}], idx, [root], repo=root, diff_urls=[self._CHILD_URL])
		self.assertEqual([], errs)
	# 2026-12-30
	# "Allow explicitly declared lowercase procedural script modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1362
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg_dir = root / 'ꘖ/data/arch-reviews/packages'
			pkg_dir.mkdir(parents=True)
			decl = ['scripts/a/Php/prune_logs.php', 'scripts/a/xref_runner.py', 'scripts/a/MissingClass.py', 'MagentoDbPrivilegePreflight.PREFLIGHT_PHP']
			(pkg_dir / 'p.json').write_text(json.dumps({'declared_participants': decl, 'spec_text': '- Participants: `scripts/a/Php/prune_logs.php`, `scripts/a/xref_runner.py`, `scripts/a/MissingClass.py`'}), encoding='utf-8')
			idx = {'approved_subjects': {'s1': {'issue_url': self._CHILD_URL, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/p.json'}}}
			ok_php = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/Php/prune_logs.php', 'symbols': set(), 'top_classes': set()}], idx, [root], repo=root, diff_urls=[self._CHILD_URL])
			ok_py = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/xref_runner.py', 'symbols': {'main'}, 'top_classes': set()}], idx, [root], repo=root, diff_urls=[self._CHILD_URL])
			bad_und = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/Php/rogue.php', 'symbols': set(), 'top_classes': set()}], idx, [root], repo=root, diff_urls=[self._CHILD_URL])
			bad_cls = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/MissingClass.py', 'symbols': {'Other'}, 'top_classes': {'Other'}}], idx, [root], repo=root, diff_urls=[self._CHILD_URL])
		self.assertEqual(([], []), (ok_php, ok_py))
		self.assertTrue(bool(bad_und) and bool(bad_cls))
	# 2026-12-30
	# "Allow explicitly declared lowercase procedural script modules in DesignProxyEvaluator":
	# https://github.com/dmitry-ai/harness/issues/1362
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			pkg_dir = root / 'ꘖ/data/arch-reviews/packages'
			pkg_dir.mkdir(parents=True)
			decl = ['scripts\\a\\Php\\prune_logs.php', 'root_helper.mjs', 'MagentoDbPrivilegePreflight.PREFLIGHT_PHP']
			(pkg_dir / 'w.json').write_text(json.dumps({'declared_participants': decl, 'spec_text': '- Participants: `scripts\\a\\Php\\prune_logs.php`, `root_helper.mjs`'}), encoding='utf-8')
			(pkg_dir / 's.json').write_text(json.dumps({'declared_participants': ['scripts/a/my_service.py', 'MyService'], 'spec_text': '- Participants: `scripts/a/my_service.py`, `MyService`'}), encoding='utf-8')
			idx_w = {'approved_subjects': {'s1': {'issue_url': self._CHILD_URL, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/w.json'}}}
			idx_s = {'approved_subjects': {'s1': {'issue_url': self._CHILD_URL, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/s.json'}}}
			ok_win = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/Php/prune_logs.php', 'symbols': set(), 'top_classes': set()}], idx_w, [root], repo=root, diff_urls=[self._CHILD_URL])
			ok_mjs = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'root_helper.mjs', 'symbols': set(), 'top_classes': set()}], idx_w, [root], repo=root, diff_urls=[self._CHILD_URL])
			bad_single = DesignProxyEvaluator.verify_code_entries([{'head_cross_imports': set(), 'new_cross_imports': set(), 'rel': 'scripts/a/my_service.py', 'symbols': set(), 'top_classes': set()}], idx_s, [root], repo=root, diff_urls=[self._CHILD_URL])
		self.assertEqual(([], []), (ok_win, ok_mjs))
		self.assertTrue(bool(bad_single))
	# 2026-12-30
	# "Fix DesignlessCodeDiffCapSpecification ignoring unified_design flag":
	# https://github.com/dmitry-ai/harness/issues/1400
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			m8 = {f'scripts/m{i}.py': {'sha256': str(i)} for i in range(8)}
			m9 = {**m8, 'scripts/m8.py': {'sha256': '8'}}
			man_ok = {k: {'base_file_sloc': 10, 'diff_sloc': 10, 'file_sloc': 20} for k in m9}
			man_big = {k: {'base_file_sloc': 10, 'diff_sloc': 60, 'file_sloc': 70} for k in m8}
			ctx = {'issue_url': self._CHILD_URL, 'repo': root, 'root': root, 'unified_design': True}
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertEqual([], DesignlessCodeDiffCapSpecification.evaluate('code_diff', m8, man_ok, ctx))
				over_u = DesignlessCodeDiffCapSpecification.evaluate('code_diff', m9, man_ok, ctx)
				over_s = DesignlessCodeDiffCapSpecification.evaluate('code_diff', m8, man_big, ctx)
			self.assertTrue(any(('DESIGNLESS_CODE_DIFF_CAP_EXCEEDED' in e and '9/8' in e for e in over_u)))
			self.assertTrue(any(('DESIGNLESS_CODE_DIFF_CAP_EXCEEDED' in e and '480/450' in e for e in over_s)))
	# 2026-12-31
	# "Include intermediate parent issue URLs in DesignIssueScopeResolver.scoped_urls":
	# https://github.com/dmitry-ai/harness/issues/1521
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ev = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo'
			pkg_dir = root / 'ꘖ/data/arch-reviews/packages'
			ev.mkdir(parents=True)
			pkg_dir.mkdir(parents=True)
			u200, u201, u202 = (self._PARENT_URL, self._CHILD_URL, 'https://github.com/dmitry-ai/demo-repo/issues/202')
			(ev / 'issue-201.json').write_text(json.dumps({'number': 201, 'parent_number': 200}), encoding='utf-8')
			(ev / 'issue-202.json').write_text(json.dumps({'number': 202, 'parent_number': 201}), encoding='utf-8')
			(pkg_dir / 'd200.json').write_text(json.dumps({'spec_text': '## Subtask Slices\n1. `S1`: `scripts/a/One.py`\n'}), encoding='utf-8')
			(pkg_dir / 'd201.json').write_text(json.dumps({'spec_text': '## Subtask Slices\n1. `S1A`: `scripts/a/One.py`, `scripts/a/Two.py`\n'}), encoding='utf-8')
			idx = {'approved_subjects': {'a': {'issue_url': u200, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/d200.json'}, 'b': {'issue_url': u201, 'kind': 'design', 'package': 'ꘖ/data/arch-reviews/packages/d201.json'}}}
			self.assertEqual(u200, DesignIssueScopeResolver.resolve_parent_issue_url(u202, [root], None))
			self.assertEqual({u200.lower(), u201.lower(), u202.lower()}, DesignIssueScopeResolver.scoped_urls([u202], [root], None))
			with patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertEqual([], DesignProxyEvaluator.verify_subtask_slice(['scripts/a/One.py', 'scripts/a/Two.py'], idx, [root], {'diff_urls': [u202], 'repo': root}))
	# 2026-12-31
	# "Include intermediate parent issue URLs in DesignIssueScopeResolver.scoped_urls":
	# https://github.com/dmitry-ai/harness/issues/1521
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			ev = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo'
			ev.mkdir(parents=True)
			u202 = 'https://github.com/dmitry-ai/demo-repo/issues/202'
			(ev / 'issue-202.json').write_text(json.dumps({'number': 202, 'parent_number': 201}), encoding='utf-8')
			frag = 'https://github.com/dmitry-ai/demo-repo/issues/999999#issuecomment-1'
			canon = 'https://github.com/dmitry-ai/demo-repo/issues/999999'
			self.assertEqual(canon, DesignIssueScopeResolver.resolve_parent_issue_url(frag, [root], None))
			self.assertEqual({frag.lower(), canon.lower()}, DesignIssueScopeResolver.scoped_urls([frag], [root], None))
			with patch.object(DesignIssueScopeResolver, 'resolve_parent_issue_url', return_value=u202):
				self.assertEqual({u202.lower()}, DesignIssueScopeResolver.scoped_urls([u202], [root], None))
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`T115.t3()`
	# @used-by :meth:`T115.t4()`
	@classmethod
	def _seed_design_approval(cls, root: Path, issue_url: str, *, child_num: int | None=None) -> None:
		arch = root / 'ꘖ/data/arch-reviews'
		arch.mkdir(parents=True, exist_ok=True)
		(arch / 'index.json').write_text(json.dumps({'approved_subjects': {'s1': {'issue_url': issue_url, 'kind': 'design'}}}), encoding='utf-8')
		if None is not child_num:
			ev = root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__demo-repo'
			ev.mkdir(parents=True, exist_ok=True)
			(ev / f'issue-{child_num}.json').write_text(json.dumps({'body': 'Parent: #200\n', 'html_url': cls._CHILD_URL, 'number': child_num, 'parent_number': 200, 'repo': 'dmitry-ai/demo-repo', 'state': 'open'}), encoding='utf-8')
if '__main__' == __name__:
	unittest.main()
