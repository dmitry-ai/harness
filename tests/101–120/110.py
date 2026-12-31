# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.AuditReportReceiptLedger import AuditReportReceiptLedger as _warm_ledger
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator as _warm_dpe
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.Evaluator import Evaluator
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification as _warm_ro
from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification as _warm_rg
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver as _warm_ror
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ResponseUnitDigestSpecification import ResponseUnitDigestSpecification
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.lib.markdown import dfh_markdown_it_parser
import atexit
import hashlib
import json
import shutil
import tempfile
import unittest
# 2026-12-28
# "Implement AuditReportReceiptLedger proxy for informational audit reports":
# https://github.com/dmitry-ai/harness/issues/1159
# @used-by :mod:`unittest`
class T110(unittest.TestCase):
	_CID = '11111111-1111-4111-8111-111111111159'
	_ISSUE = 'https://github.com/dmitry-ai/harness/issues/1159'
	_PARENT = 'https://github.com/dmitry-ai/harness/issues/1064'
	_SEED_CACHE: dict[str, tuple[Path, dict]] = {}
	_TMP = Path(tempfile.mkdtemp(prefix='df_t110_')).resolve()
	_WARM = (dfh_markdown_it_parser(preserve_links=True, html=False), TriggerClassifier.classify_markdown('# 1. Architecture Falsifier\nWarm.\n'), Evaluator().evaluate_response(_TMP, {'conversation_id': _CID, 'touched_files': [], 'turn_id': 'w'}, '# 1. Architecture Falsifier\nWarm.\n', conversation_id=_CID), _warm_ledger.covers_unit({'heading': '# 1. Architecture Falsifier', 'section_origin': 'root', 'text': '# 1. Architecture Falsifier\nWarm.\n'}, {}, _CID, ()), _warm_dpe, _warm_rg, _warm_ro, _warm_ror)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, turn = self._seed_case('happy')
		ev = Evaluator()
		one_sig = '# 1. Architecture Falsifier\nRound 1 approved for `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		full = '# 1. Architecture Falsifier\nRound 1 (`arch-auditor`) approved `scripts/Df/Harness/Arch/Evaluator.py` and gates/__init__.py; verified via `pytest tests/81–100/85.py` and `git diff scripts/Df/Harness/Arch/Evaluator.py`.\n'
		with self._fast_ctx(root):
			for txt in (one_sig, full):
				res = ev.evaluate_response(root, turn, txt, conversation_id=self._CID)
				self.assertTrue(res['verified'], (txt, res))
				self.assertEqual([], res['violations'])
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, turn = self._seed_case('f1_bypass', {'with_design': True})
		ev = Evaluator()
		cw = f'# 1. Completed Work\nImplemented [Issue #1064]({self._PARENT}) in `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		split_m = f'{cw}\n# 2. Notes\n- M-1: Refactor `scripts/Df/Harness/Arch/Evaluator.py` pipeline.\n- M-2: Introduce `class NewRouter` subsystem.\n- M-3: Wire into `STOP_GATES` registry.\n\n# 3. Architecture Falsifier\nRound 1 approved `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		flag_mix = f'{cw}"architecture_change": true\n\n# 2. Architecture Falsifier\nRound 1 approved `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		with self._fast_ctx(root):
			for txt in (split_m, flag_mix):
				res = ev.evaluate_response(root, turn, txt, conversation_id=self._CID)
				self.assertFalse(res['verified'], res)
				self.assertTrue(any(('MISSING_ARCH_AUDIT_RECEIPT' in v for v in res['violations'])), res['violations'])
		units = ResponseUnitDigestSpecification.extract_units('- M-1: Refactor `scripts/Df/Harness/Arch/Evaluator.py`.\n\n# 1. Summary\nDone.\n')
		self.assertTrue(any((u['has_proposal_markers'] for u in units['unit_details'])), units)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, turn = self._seed_case('f3_smuggle')
		ev = Evaluator()
		attacks = ('scripts/Rogue.py...', 'scripts/Rogue.py,ok', 'scripts/Rogue.py(note)', 'scripts/Rogue.py;tests/test_a.py', 'scripts/Rogue.py#L10', 'scripts/Rogue.py/tests/test_a.py', '../scripts/Df/Harness/Arch/Evaluator.py', '[![x](scripts/Rogue.py)](https://example.com)', '![x](scripts/Rogue.py)')
		with self._fast_ctx(root):
			for payload in attacks:
				txt = f'# 1. Architecture Falsifier\nRound 1 (`arch-auditor`) verified {payload}.\n'
				res = ev.evaluate_response(root, turn, txt, conversation_id=self._CID)
				self.assertFalse(res['verified'], (payload, res))
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root, turn = self._seed_case('f10_html')
		ev = Evaluator()
		attacks = ('# 1. Architecture Falsifier\n<div>\nscripts/Rogue.py\n</div>\n', '# 1. Architecture Falsifier\n<div>\n- M-1: Refactor scripts/Rogue.py\n</div>\n', '# 1. Architecture Falsifier\n<h2>Target Architecture</h2>\nRound 1 (`arch-auditor`) approved `scripts/Df/Harness/Arch/Evaluator.py`.\n', '# 1. Architecture Falsifier <img alt="Target Architecture">\nRound 1 (`arch-auditor`) approved `scripts/Df/Harness/Arch/Evaluator.py`.\n', '# 1. Architecture Falsifier\nRound 1 (`arch-auditor`): See <a href="scripts/Rogue.py">diff</a>.\n', '# 1. Architecture Falsifier\nRound 1 (`arch-auditor`): <img src="scripts/Rogue.py">.\n')
		with self._fast_ctx(root):
			for txt in attacks:
				res = ev.evaluate_response(root, turn, txt, conversation_id=self._CID)
				self.assertFalse(res['verified'], (txt, res))
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		ev = Evaluator()
		txt = '# 1. Architecture Falsifier\nRound 1 (`arch-auditor`) approved `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		ro_root, ro_turn = self._seed_case('ro_block', {'readonly': True})
		for_root, for_turn = self._seed_case('foreign_block', {'owner': '22222222-2222-4222-8222-222222222222'})
		pend_pkg = {'p1': {'issue_url': self._ISSUE, 'parent_id': self._CID, 'recorded_at': '2026-12-28T02:00:00+00:00', 'state': 'dispatched', 'subject_kind': 'code_diff'}}
		p_root, p_turn = self._seed_case('pending_cd', {'packages': pend_pkg, 'with_design': True})
		bad_root, bad_turn = self._seed_case('digest_mismatch', {'override_sha': '0' * 64})
		del_wt = str(self._TMP / 'ꘖ/data/worktrees/gone-wt')
		sup_pkg = {'p0': {'issue_url': self._ISSUE, 'parent_id': self._CID, 'recorded_at': '2026-12-28T00:10:00+00:00', 'state': 'dispatched', 'subject_kind': 'code_diff', 'target_repo': del_wt}}
		s_root, s_turn = self._seed_case('superseded_wt', {'packages': sup_pkg})
		with self._fast_ctx():
			self.assertFalse(ev.evaluate_response(ro_root, ro_turn, txt, conversation_id=self._CID)['verified'])
			self.assertFalse(ev.evaluate_response(for_root, for_turn, txt, conversation_id=self._CID)['verified'])
			self.assertFalse(ev.evaluate_response(p_root, p_turn, txt, conversation_id=self._CID)['verified'])
			self.assertFalse(ev.evaluate_response(bad_root, bad_turn, txt, conversation_id=self._CID)['verified'])
			self.assertTrue(ev.evaluate_response(s_root, s_turn, txt, conversation_id=self._CID)['verified'])
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		older = {'issue_url': self._ISSUE, 'recorded_at': '2026-12-28T01:00:00+00:00', 'sha256': 'a' * 64}
		newer = {'issue_url': self._ISSUE, 'recorded_at': '2026-12-28T02:00:00+00:00', 'sha256': 'b' * 64}
		d1, b1 = ({}, {})
		RepoReceiptSpecification.merge_approved_modules(d1, {'dmitry-ai/harness::scripts/a.py': older}, b1)
		RepoReceiptSpecification.merge_approved_modules(d1, {'scripts/a.py': newer}, b1)
		d2, b2 = ({}, {})
		RepoReceiptSpecification.merge_approved_modules(d2, {'scripts/a.py': newer}, b2)
		RepoReceiptSpecification.merge_approved_modules(d2, {'dmitry-ai/harness::scripts/a.py': older}, b2)
		self.assertEqual(newer['sha256'], d1['dmitry-ai/harness::scripts/a.py']['sha256'])
		self.assertEqual(d1, d2)
		f1, f2 = (self._TMP / 'm1/ꘖ/data/arch-reviews/index.json', self._TMP / 'm2/ꘖ/data/arch-reviews/index.json')
		for fp, pay in ((f1, {'approved_modules': {'dmitry-ai/harness::scripts/a.py': older}, 'packages': {'k1': {'state': 'recorded'}}}), (f2, {'approved_modules': {'scripts/a.py': newer}, 'packages': {'k2': {'state': 'dispatched'}}})):
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(json.dumps(pay), encoding='utf-8')
		merged, _ = Enforcement.load_merged_index([f1, f2])
		self.assertEqual({'k1', 'k2'}, set(merged['packages']))
		self.assertEqual(newer['sha256'], merged['approved_modules']['dmitry-ai/harness::scripts/a.py']['sha256'])
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, turn = self._seed_case('reg_and_spec', {'with_design': True})
		ev = Evaluator()
		txt = '# 1. Architecture Falsifier\nRound 1 (`arch-auditor`) approved `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		fake_trig = {'reasons': ['architecture_section_with_components', 'repeat_defect_regression:Evaluator.py', 'sibling_defect_cluster:Arch'], 'regression_escalated': True, 'signals': ['code_file', 'subagent_role'], 'significant': True, 'triggered': True}
		with self._fast_ctx(root):
			with patch.object(TriggerClassifier, 'classify_markdown', return_value=fake_trig):
				res = ev.evaluate_response(root, turn, txt, conversation_id=self._CID)
			self.assertTrue(res['verified'], res)
			spec_cw = f'# 1. Completed Work\n## 1.1. Architecture Review\nImplemented [Issue #1064]({self._PARENT}) in `scripts/Df/Harness/Arch/Evaluator.py`.\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Guard disclosures.\n- **Participants:** `scripts/Df/Harness/Arch/Evaluator.py`, `AuditReportReceiptLedger`\n- **Collaboration:** Proxy checks receipts.\n- **Consequences:** Fail-closed.\n'
			res_spec = ev.evaluate_response(root, turn, spec_cw, conversation_id=self._CID)
			self.assertTrue(res_spec['verified'], res_spec)
	# 2026-12-31
	# "Exempt completed audited worktree summaries in Arch Evaluator":
	# https://github.com/dmitry-ai/harness/issues/1593
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		root, turn = self._seed_case('reg_and_spec', {'with_design': True})
		ev = Evaluator()
		cw = f'# 1. Completed Work\n## 1.1. Architecture Summary\nImplemented [Issue #1064]({self._PARENT}) in `scripts/Df/Harness/Arch/Evaluator.py` (`class Evaluator`).\n'
		prop = f'# 1. Proposed Architecture\n- M-1: Introduce `class NewRouter` in `scripts/Df/Harness/Arch/Evaluator.py`.\n'
		with self._fast_ctx(root):
			ok = ev.evaluate_response(root, turn, cw, conversation_id=self._CID)
			bad = ev.evaluate_response(root, turn, prop, conversation_id=self._CID)
		self.assertTrue(ok['verified'], ok)
		self.assertEqual([], ok['violations'])
		self.assertFalse(bad['verified'], bad)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`T110._write_index()`
	@staticmethod
	def _design_spec(mods: list[str]) -> str:
		parts = ', '.join((f'`{m}`' for m in mods))
		return f'## Architecture\n- **Pattern:** Proxy\n- **Category:** Structural\n- **Intent:** Guard audit disclosures.\n- **Participants:** {parts}, `AuditReportReceiptLedger`\n- **Collaboration:** Proxy checks receipts.\n- **Consequences:** Fail-closed.\n'
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`T110.t1()`
	# @used-by :meth:`T110.t2()`
	# @used-by :meth:`T110.t3()`
	# @used-by :meth:`T110.t4()`
	# @used-by :meth:`T110.t5()`
	# @used-by :meth:`T110.t7()`
	# @used-by :meth:`T110.t8()`
	@staticmethod
	def _fast_ctx(root: Path | None=None) -> ExitStack:
		stack = ExitStack()
		stack.enter_context(patch.object(_warm_rg, 'evaluate_markdown', return_value={'escalated': False, 'reasons': [], 'repeat_defect_modules': [], 'sibling_clusters': []}))
		stack.enter_context(patch('Df.Harness.Arch.ReadOnlyTurnSpecification.dfh_project_paths', side_effect=ValueError))
		stack.enter_context(patch('Df.Harness.lib.path_template.dfh_is_linked', return_value=False))
		stack.enter_context(patch('Df.Harness.Arch.AuditReportReceiptLedger.dfh_is_linked', return_value=False))
		stack.enter_context(patch.object(_warm_ror, 'resolve_repo_owner', side_effect=lambda p, **_k: root or Path(p)))
		stack.enter_context(patch.object(Enforcement, 'arch_index_paths', side_effect=lambda r, _c=None: [Path(r) / 'ꘖ/data/arch-reviews/index.json'] if None is not r else []))
		return stack
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`T110.t1()`
	# @used-by :meth:`T110.t2()`
	# @used-by :meth:`T110.t3()`
	# @used-by :meth:`T110.t4()`
	# @used-by :meth:`T110.t5()`
	# @used-by :meth:`T110.t7()`
	# @used-by :meth:`T110.t8()`
	# @used-by tests/101–120/110.py
	@classmethod
	def _seed_case(cls, name: str, opts: dict | None=None) -> tuple[Path, dict]:
		if name in cls._SEED_CACHE:
			r = cls._SEED_CACHE[name]
		else:
			cfg = opts or {}
			root = cls._TMP / name
			ar = root / 'ꘖ/data/arch-reviews'
			(ar / 'packages').mkdir(parents=True, exist_ok=True)
			(root / 'rules').mkdir(parents=True, exist_ok=True)
			(root / 'rules/12-architecture.md').write_text('# Arch\n', encoding='utf-8')
			mods = cfg.get('mods') or ['scripts/Df/Harness/Arch/Evaluator.py', 'scripts/Df/Harness/gates/__init__.py']
			hashes = {m: hashlib.sha256(m.encode('utf-8')).hexdigest() for m in mods}
			cls._write_index(root, ar, cfg, hashes)
			turn = {'conversation_id': cls._CID, 'touched_files': [] if cfg.get('readonly') else [str(root / mods[0])], 'turn_id': f't-{name}'}
			r = (root, turn)
			cls._SEED_CACHE[name] = r
		return r
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`T110._seed_case()`
	@classmethod
	def _write_index(cls, root: Path, ar: Path, cfg: dict, hashes: dict[str, str]) -> None:
		owner, iss = (cfg.get('owner', cls._CID), cfg.get('issue_url', cls._ISSUE))
		repo = str(cfg.get('repo', root))
		pkg_rel, d_rel = ('ꘖ/data/arch-reviews/packages/cd-1.json', 'ꘖ/data/arch-reviews/packages/des-1.json')
		(root / pkg_rel).write_text(json.dumps({'issue_url': iss, 'module_hashes': hashes, 'subject_kind': 'code_diff', 'target_repo': repo}), encoding='utf-8')
		(root / d_rel).write_text(json.dumps({'declared_participants': [*hashes, 'AuditReportReceiptLedger'], 'issue_url': cls._PARENT, 'spec_text': cls._design_spec(list(hashes)), 'subject_kind': 'design'}), encoding='utf-8')
		app_mods = {f"{cfg.get('slug', 'dmitry-ai/harness')}::{m}": {'issue_url': iss, 'recorded_at': '2026-12-28T01:00:00+00:00', 'sha256': cfg.get('override_sha', h)} for m, h in hashes.items()}
		subjs = {'cd1': {'issue_url': iss, 'kind': 'code_diff', 'package': pkg_rel, 'parent_id': owner, 'recorded_at': '2026-12-28T01:00:00+00:00', 'review_id': 'r1', 'target_repo': repo}}
		if cfg.get('with_design'):
			subjs['d1'] = {'issue_url': cls._PARENT, 'kind': 'design', 'package': d_rel, 'parent_id': owner, 'recorded_at': '2026-12-28T00:50:00+00:00', 'review_id': 'r0'}
		idx = {'approved_modules': app_mods, 'approved_subjects': subjs, 'open_findings': list(cfg.get('open_findings') or ()), 'packages': dict(cfg.get('packages') or {}), 'reviews': [{'parent_id': owner, 'review_id': 'r1'}]}
		(ar / 'index.json').write_text(json.dumps(idx), encoding='utf-8')
for _n, _o in (('happy', None), ('f1_bypass', {'with_design': True}), ('f3_smuggle', None), ('f10_html', None), ('ro_block', {'readonly': True}), ('foreign_block', {'owner': '22222222-2222-4222-8222-222222222222'}), ('pending_cd', {'packages': {'p1': {'issue_url': T110._ISSUE, 'parent_id': T110._CID, 'recorded_at': '2026-12-28T02:00:00+00:00', 'state': 'dispatched', 'subject_kind': 'code_diff'}}, 'with_design': True}), ('digest_mismatch', {'override_sha': '0' * 64}), ('superseded_wt', {'packages': {'p0': {'issue_url': T110._ISSUE, 'parent_id': T110._CID, 'recorded_at': '2026-12-28T00:10:00+00:00', 'state': 'dispatched', 'subject_kind': 'code_diff', 'target_repo': str(T110._TMP / 'ꘖ/data/worktrees/gone-wt')}}}), ('reg_and_spec', {'with_design': True})):
	T110._seed_case(_n, _o)
if '__main__' == __name__:
	unittest.main()
