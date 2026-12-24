# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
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
_CID = '33333333-4444-4555-8666-777777777777'
_TK = 'b' * 40
# @used-by :meth:`AspectPolicyLiteAndMetaTests.test_01_lite_preset_in_turn_aspect_policy_activates_deferral_and_preserves_non_waivables()`
# @used-by :meth:`AspectPolicyLiteAndMetaTests.test_02_journal_header_projects_aspect_policy_block_and_preserves_clean_body_sha()`
# @used-by :meth:`AspectPolicyLiteAndMetaTests.test_05_corrupt_sidecar_owner_isolation_traversal_and_no_orphan_lock_sidecar()`
def _write_turn_state(tdir: Path, *, status: str='open', policy: dict | None=None) -> Path:
	tdir.mkdir(parents=True, exist_ok=True)
	doc = {'conversation_id': _CID, 'key': _TK, 'status': status}
	if None is not policy:
		doc['aspect_policy'] = policy
	st_p = tdir / f'{_TK}.json'
	st_p.write_text(json.dumps(doc, ensure_ascii=False), encoding='utf-8')
	return st_p
# @used-by :mod:`unittest`
class AspectPolicyLiteAndMetaTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_lite_preset_in_turn_aspect_policy_activates_deferral_and_preserves_non_waivables(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.StopChecksGate import StopChecksGate
		pol = {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'pol-lite-873', 'presets': ['lite']}
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / 'proj' / '\ua616/data/turns'
			_write_turn_state(tdir, status='open', policy=pol)
			lease = GateEnforcementPolicy.load_active_lease(tdir, _CID, _TK)
			self.assertIsNotNone(lease)
			self.assertEqual('aspect_policy_preset', lease.get('source'))
			self.assertEqual('pol-lite-873', lease.get('policy_sha256'))
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(tdir, '99999999-4444-4555-8666-777777777777', _TK))
			st_tdd = {'aspect_policy': pol, 'conversation_id': _CID, 'key': _TK, 'prepared': {'body_sha256': 'a' * 64}, 'readiness_check': {'verified': True}, 'scatter_banner_check': {'valid': True}, 'status': 'prepared', 'tdd_check': {'verified': False, 'violations': ['TDD missing']}}
			self.assertIsNone(StopChecksGate().run(st_tdd, turns_dir=tdir))
			st_nw = {**st_tdd, 'scatter_banner_check': {'issues': ['FILE-6 missing banner'], 'valid': False}}
			hit = StopChecksGate().run(st_nw, turns_dir=tdir)
			self.assertIsNotNone(hit)
			self.assertIn('FILE-6', hit['reason'])
			_write_turn_state(tdir, status='delivered', policy=pol)
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(tdir, _CID, _TK, allow_prepared=True))
	# @used-by :mod:`unittest`
	def test_02_journal_header_projects_aspect_policy_block_and_preserves_clean_body_sha(self) -> None:
		from Df.Harness.Meta.Blocks import Blocks
		from Df.Harness.Meta.Builders import Builders
		from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
		pol = {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {'turn.read_only': ['any']}}, 'policy_sha256': 'pol-hdr-873', 'presets': ['lite']}
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			tdir = root / '\ua616/data/turns'
			st_p = _write_turn_state(tdir, status='open', policy=pol)
			blk = Blocks.build_aspect_policy(st_p)
			self.assertIsInstance(blk, dict)
			self.assertEqual('pol-hdr-873', blk['Policy SHA-256'])
			self.assertEqual(['lite'], blk['Presets'])
			self.assertEqual({'doc4.markdown_table': ['chat_reply']}, blk['Grants'])
			self.assertEqual({'turn.read_only': ['any']}, blk['Restrictions'])
			native = {'conversation_id': _CID, 'platform': 'antigravity'}
			turn = {'requests': [{'id': f'{_CID}-0', 'native_step': 0, 'text': 'hi'}], 'start_step': 0, 'turn_id': f'ag-{_CID}-0', 'turn_index': 1}
			meta = Builders.build_journal(root, native, turn, conversation_steps=[1], journal_dir=root / '\ua66e', steps=[1], turn_key=_TK, turn_state_path=st_p)
			self.assertIn('Aspect Policy', meta)
			body = '# 1. Result\n\nClean body.  \n'
			rendered = HeaderRenderer.prepend(body, meta)
			parsed, stripped = HeaderRenderer.extract_leading(rendered)
			self.assertIsInstance(parsed, dict)
			self.assertEqual(body, stripped)
			st_empty = _write_turn_state(tdir, status='open', policy={'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'empty-sha', 'presets': []})
			self.assertIsNone(Blocks.build_aspect_policy(st_empty))
	# @used-by :mod:`unittest`
	def test_03_turn_begin_message_surfaces_active_aspect_policy_and_omits_empty(self) -> None:
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve() / 'proj'
			root.mkdir(parents=True, exist_ok=True)
			res_active = {'aspect_policy_digest': {'active_grants': {'doc4.markdown_table': ['chat_reply']}, 'active_restrictions': {'turn.read_only': ['any']}, 'policy_sha256': '1234567890abcdef', 'presets': ['lite']}, 'conversation_id': _CID, 'turn_key': _TK}
			msg_active = dfh_format_turn_begin_message(root, res_active, conversation_id=_CID)['injectSteps'][0]['systemMessage']['systemMessage']
			self.assertIn('aspect_policy=', msg_active)
			self.assertIn('presets=lite', msg_active)
			self.assertIn('doc4.markdown_table:chat_reply', msg_active)
			self.assertIn('turn.read_only:any', msg_active)
			res_empty = {'aspect_policy_digest': {'active_grants': {}, 'active_restrictions': {}, 'policy_sha256': '0' * 64, 'presets': []}, 'conversation_id': _CID, 'turn_key': _TK}
			msg_empty = dfh_format_turn_begin_message(root, res_empty, conversation_id=_CID)['injectSteps'][0]['systemMessage']['systemMessage']
			self.assertNotIn('aspect_policy=', msg_empty)
	# @used-by :mod:`unittest`
	def test_04_hot_hook_budgets_preserved_after_stage4b_changes(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ('scripts/Df/Harness/Gate/GateEnforcementPolicy.py', 'scripts/Df/Harness/lib/hook_pre_invocation_ops.py', 'scripts/Df/Harness/lib/lite_lease.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	def test_05_corrupt_sidecar_owner_isolation_traversal_and_no_orphan_lock_sidecar(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
		pol = {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'pol-iso-873', 'presets': ['lite']}
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / 'proj' / '\ua616/data/turns'
			_write_turn_state(tdir, status='open', policy=pol)
			GateEnforcementPolicy.record_deferred_pre_tools(tdir, _CID, _TK, ['code_style'])
			LiteOverrideStore.mark_prepared(tdir, _CID, _TK, response_sha256='f' * 64, deferred_gates=['tdd'])
			self.assertFalse((tdir / f'{_TK}-lite-override.lock').exists())
			self.assertFalse(GateEnforcementPolicy._GateEnforcementPolicy__has_lite_candidate(tdir, _CID, '../escape'))
			(tdir / f'{_TK}-lite-override.json').write_text('{corrupt', encoding='utf-8')
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(tdir, _CID, _TK))
			(tdir / f'{_TK}-lite-override.json').unlink()
			(tdir / f'{_TK}.json').write_text(json.dumps({'aspect_policy': pol, 'conversation_id': '', 'key': _TK, 'status': 'open'}), encoding='utf-8')
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(tdir, _CID, _TK))
			(tdir / f'{_TK}.json').write_text(json.dumps({'aspect_policy': pol, 'conversation_id': _CID, 'key': 'other', 'status': 'open'}), encoding='utf-8')
			self.assertIsNone(GateEnforcementPolicy.load_active_lease(tdir, _CID, _TK))
if '__main__' == __name__:
	unittest.main()