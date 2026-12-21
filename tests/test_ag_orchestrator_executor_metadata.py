# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import override
import json
import sqlite3
import sys
import tempfile
import unittest
import uuid
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Platform.Antigravity.ExecutorMetadataReader import ExecutorMetadataReader
from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib import ag_inputs, ag_metadata, ag_wire
# 2026-12-21 "Support dual-model Orchestrator in ag_wire and move model tiers to runtime.json": https://github.com/dmitry-ai/harness/issues/807
# @used-by :func:`_wire_str()`
# @used-by :meth:`AgOrchestratorExecutorMetadataTests._write_ag_db()`
# @used-by :meth:`AgOrchestratorExecutorMetadataTests._write_user_step_blob()`
def _varint(value: int) -> bytes:
	out = bytearray()
	while 127 < value:
		out.append(value & 127 | 128)
		value >>= 7
	out.append(value)
	return bytes(out)
# @used-by :meth:`AgOrchestratorExecutorMetadataTests._write_ag_db()`
def _wire_str(path: tuple[int, ...], value: str) -> bytes:
	raw = value.encode('utf-8')
	for field in reversed(path):
		raw = _varint(field << 3 | 2) + _varint(len(raw)) + raw
	return raw
# @used-by :mod:`unittest`
class AgOrchestratorExecutorMetadataTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.tmp = tempfile.TemporaryDirectory()
		self.addCleanup(self.tmp.cleanup)
		self.root = Path(self.tmp.name).resolve()
		self.backend = self.root / 'ag_backend'
		(self.backend / 'conversations').mkdir(parents=True)
		(self.backend / 'brain').mkdir(parents=True)
		self.parent_id = str(uuid.uuid4())
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_05_orchestrator_multimodel_history_verifies_cleanly_and_catches_rogue_step()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_06_fail_closed_tier_roles_reject_tiers_while_browser_flash_remains_allowed()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
	def _ag_ops(self, custom_cfg: dict | None=None) -> dict:
		cfg = custom_cfg if None is not custom_cfg else SettingsLoader(WT_ROOT / 'runtime.json').run()
		return {'settings': lambda: cfg, 'platform_settings': lambda name: cfg['platforms'][name]}
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_05_orchestrator_multimodel_history_verifies_cleanly_and_catches_rogue_step()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_06_fail_closed_tier_roles_reject_tiers_while_browser_flash_remains_allowed()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
	def _register_child(self, cid: str, agent: str, selection: str | None) -> None:
		conn = sqlite3.connect(self.backend / 'conversation_summaries.db')
		try:
			conn.execute('CREATE TABLE IF NOT EXISTS conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,agent_name TEXT)')
			conn.execute('INSERT INTO conversation_summaries(conversation_id,parent_conversation_id,agent_name) VALUES(?,?,?)', (cid, self.parent_id, agent))
			conn.commit()
		finally:
			conn.close()
		prompt = f'Assigned review task {cid}'
		child_log = self.backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		child_log.parent.mkdir(parents=True, exist_ok=True)
		child_log.write_text(json.dumps({'type': 'SYSTEM_MESSAGE', 'content': prompt}) + '\n', encoding='utf-8')
		parent_log = self.backend / 'brain' / self.parent_id / '.system_generated/logs/transcript_full.jsonl'
		parent_log.parent.mkdir(parents=True, exist_ok=True)
		sub = {'TypeName': agent, 'Prompt': prompt}
		if None is not selection:
			sub['Model'] = selection
		with parent_log.open('a', encoding='utf-8') as stream:
			stream.write(json.dumps({'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'invoke_subagent', 'args': {'Subagents': [sub]}}]}) + '\n')
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_05_orchestrator_multimodel_history_verifies_cleanly_and_catches_rogue_step()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_06_fail_closed_tier_roles_reject_tiers_while_browser_flash_remains_allowed()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
	def _write_ag_db(self, cid: str, generations: list[str], configs: list[str], model_ids: list[int]=()) -> None:
		db_path = self.backend / 'conversations' / f'{cid}.db'
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE steps(idx INTEGER,step_type INTEGER,status INTEGER,metadata BLOB)')
		for idx, mid in enumerate(model_ids or [11], 1):
			conn.execute('INSERT INTO steps VALUES(?,15,3,?)', (idx, _varint(11 << 3) + _varint(mid)))
		if generations:
			conn.execute('CREATE TABLE gen_metadata(idx INTEGER,data BLOB,size INTEGER)')
			for idx, gen in enumerate(generations):
				blob = _wire_str((1, 19), gen)
				conn.execute('INSERT INTO gen_metadata VALUES(?,?,?)', (idx, blob, len(blob)))
		if configs:
			conn.execute('CREATE TABLE executor_metadata(idx INTEGER,data BLOB)')
			for idx, cfg in enumerate(configs):
				conn.execute('INSERT INTO executor_metadata VALUES(?,?)', (idx, _wire_str((10, 1, 28), cfg)))
		conn.commit()
		conn.close()
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_04_turn_scanner_roundtrip_normalizes_gemini_display_and_orchestrator_models()`
	# @used-by :meth:`AgOrchestratorExecutorMetadataTests.test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta()`
	def _write_user_step_blob(self, text: str) -> bytes:
		raw = text.encode('utf-8')
		inner = _varint(2 << 3 | 2) + _varint(len(raw)) + raw
		return _varint(19 << 3 | 2) + _varint(len(inner)) + inner
	# @used-by :mod:`unittest`
	def test_01_runtime_json_declares_antigravity_tiers_fail_closed_roles_and_model_pricing(self) -> None:
		cfg = SettingsLoader(WT_ROOT / 'runtime.json').run()
		ag_cfg = cfg['platforms']['antigravity']
		self.assertEqual(ag_cfg['model_tiers'], ['flash_lite', 'flash', 'pro'])
		self.assertEqual(ag_cfg['fail_closed_tier_roles'], ['ARCH', 'STRATEGIST', 'AA', 'AF'])
		pricing = cfg['model_pricing']
		for model_key in ('gemini-4-carbon', 'gemini-4-flash', 'gemini-4-helium', 'gemini-4-hydrogen', 'gemini-4-neon'):
			self.assertIn(model_key, pricing)
			for field in ('input', 'cache_read', 'output', 'thinking'):
				self.assertIsInstance(pricing[model_key][field], (int, float))
		self.assertEqual(pricing['gemini-4-neon']['input'], 3.0)
		self.assertEqual(pricing['gemini-4-neon']['cache_read'], 0.15)
		self.assertEqual(pricing['gemini-4-neon']['output'], 15.0)
		self.assertEqual(ag_inputs.dfh_antigravity_model_tiers(settings_fn=lambda: cfg), ('flash_lite', 'flash', 'pro'))
		self.assertEqual(ag_inputs.dfh_fail_closed_tier_roles(settings_fn=lambda: cfg), ('ARCH', 'STRATEGIST', 'AA', 'AF'))
		custom = {'platforms': {'antigravity': {'model_tiers': ['Custom_Tier', 'flash'], 'fail_closed_tier_roles': ['arch', 'custom_role']}}}
		self.assertEqual(ag_inputs.dfh_antigravity_model_tiers(settings_fn=lambda: custom), ('custom_tier', 'flash'))
		self.assertEqual(ag_inputs.dfh_fail_closed_tier_roles(settings_fn=lambda: custom), ('ARCH', 'CUSTOM_ROLE'))
		broken = lambda: (_ for _ in ()).throw(OSError('unavailable'))
		self.assertEqual(ag_inputs.dfh_antigravity_model_tiers(settings_fn=broken), ('flash_lite', 'flash', 'pro'))
		self.assertEqual(ag_inputs.dfh_fail_closed_tier_roles(settings_fn=broken), ('ARCH', 'STRATEGIST', 'AA', 'AF'))
	# @used-by :mod:`unittest`
	def test_02_ag_wire_parses_standard_gemini_display_and_dual_model_orchestrator(self) -> None:
		self.assertEqual(ag_wire.dfh_configuration(None), {'model': None, 'effort': None})
		self.assertEqual(ag_wire.dfh_configuration('   '), {'model': None, 'effort': None})
		self.assertEqual(ag_wire.dfh_configuration('gemini-4-neon-high'), {'model': 'gemini-4-neon', 'effort': 'high'})
		self.assertEqual(ag_wire.dfh_configuration('Gemini Neon (High)'), {'model': 'gemini-neon', 'effort': 'high'})
		self.assertEqual(ag_wire.dfh_configuration('Gemini 4 Carbon (Medium)'), {'model': 'gemini-4-carbon', 'effort': 'medium'})
		self.assertEqual(ag_wire.dfh_configuration('Gemini Helium (Low)'), {'model': 'gemini-helium', 'effort': 'low'})
		orch_neon = ag_wire.dfh_configuration('Orchestrator (Neon)')
		self.assertEqual(orch_neon['model'], 'orchestrator-neon')
		self.assertIsNone(orch_neon['effort'])
		self.assertTrue(orch_neon['dual_model'])
		self.assertEqual(orch_neon['orchestrator_family'], 'neon')
		self.assertEqual(orch_neon['orchestrator_families'], ['neon'])
		orch_slug = ag_wire.dfh_configuration('orchestrator-neon-high')
		self.assertEqual((orch_slug['model'], orch_slug['effort'], orch_slug['orchestrator_family']), ('orchestrator-neon', 'high', 'neon'))
		orch_pair = ag_wire.dfh_configuration('Orchestrator (Carbon High / Neon Medium)')
		self.assertEqual(orch_pair['model'], 'orchestrator-carbon+neon')
		self.assertEqual(orch_pair['effort'], 'high')
		self.assertTrue(orch_pair['dual_model'])
		self.assertEqual(orch_pair['orchestrator_family'], 'carbon')
		self.assertEqual(orch_pair['orchestrator_families'], ['carbon', 'neon'])
		self.assertEqual(ag_wire.dfh_configuration(orch_pair['model'])['orchestrator_families'], ['carbon', 'neon'])
	# @used-by :mod:`unittest`
	def test_03_generation_matches_executor_supports_gemini_templates_and_orchestrator_rejects_foreign(self) -> None:
		for gen, exc in (
			('gemini-4-neon', 'gemini-neon'),
			('gemini-4-neon', 'Gemini Neon (High)'),
			('gemini-4-neon-b', 'Gemini Neon (Medium)'),
			('gemini-4-hydrogen-tiered-high', 'Gemini Hydrogen (High)'),
			('gemini-helium', 'Gemini Helium (High)'),
			('gemini-4-neon', 'Orchestrator (Neon)'),
			('gemini-helium', 'Orchestrator (Neon)'),
			('gemini-4-carbon', 'Orchestrator (Carbon)'),
			('gemini-4-neon', 'Orchestrator (Carbon)'),
			('gemini-4-carbon', 'Orchestrator (Carbon High / Neon Medium)'),
			('gemini-4-neon', 'Orchestrator (Carbon High / Neon Medium)'),
			('gemini-4-neon', 'orchestrator-carbon+neon'),
		):
			self.assertTrue(ag_wire.dfh_generation_matches_executor(gen, exc), (gen, exc))
		for gen, exc in (
			('gemini-4-carbon', 'Gemini Neon (High)'),
			('gemini-4-carbon', 'Orchestrator (Neon)'),
			('gemini-helium', 'Orchestrator (Carbon High / Neon Medium)'),
			('claude-opus-4-6', 'Orchestrator (Carbon)'),
			('claude-opus-4-6', 'Orchestrator (Neon)'),
			('actually-reported', 'selected-different'),
			('', 'orchestrator-neon'),
			(None, 'gemini-4-neon'),
		):
			self.assertFalse(ag_wire.dfh_generation_matches_executor(gen, exc), (gen, exc))
	# @used-by :mod:`unittest`
	def test_04_turn_scanner_roundtrip_normalizes_gemini_display_and_orchestrator_models(self) -> None:
		proj = self.root / 'proj_scan'
		(proj / '\ua616/data').mkdir(parents=True)
		cid = str(uuid.uuid4())
		log_p = self.backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True, exist_ok=True)
		rows = [
			{'step_index': 0, 'type': 'USER_INPUT', 'content': 'First turn'},
			{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'model': 'Gemini Neon (High)', 'content': 'Done 1', 'tool_calls': []},
			{'step_index': 2, 'type': 'USER_INPUT', 'content': 'Second turn'},
			{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'model': 'Orchestrator (Carbon High / Neon Medium)', 'content': 'Done 2', 'tool_calls': []},
		]
		log_p.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		s_conn = sqlite3.connect(self.backend / 'conversation_summaries.db')
		s_conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT,parent_conversation_id TEXT,agent_name TEXT,workspace_uris TEXT,status TEXT,not_fully_idle INTEGER,killed INTEGER,last_user_input_step_index INTEGER)')
		s_conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', 'primary', json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_IDLE', 0, 0, 2))
		s_conn.commit()
		s_conn.close()
		c_conn = sqlite3.connect(self.backend / 'conversations' / f'{cid}.db')
		c_conn.execute('CREATE TABLE steps(idx INTEGER,step_type INTEGER,status INTEGER,step_format INTEGER,step_payload BLOB)')
		c_conn.execute('INSERT INTO steps VALUES(0,14,3,0,?)', (self._write_user_step_blob('First turn'),))
		c_conn.execute('INSERT INTO steps VALUES(1,15,3,0,?)', (b'',))
		c_conn.execute('INSERT INTO steps VALUES(2,14,3,0,?)', (self._write_user_step_blob('Second turn'),))
		c_conn.execute('INSERT INTO steps VALUES(3,15,3,0,?)', (b'',))
		c_conn.commit()
		c_conn.close()
		scanned = TurnScanner(proj, cid, backend=self.backend).scan()
		self.assertEqual(len(scanned['turns']), 2)
		self.assertEqual((scanned['turns'][0]['model'], scanned['turns'][0]['effort']), ('gemini-neon', 'high'))
		self.assertEqual((scanned['turns'][1]['model'], scanned['turns'][1]['effort']), ('orchestrator-carbon+neon', 'high'))
	# @used-by :mod:`unittest`
	def test_05_orchestrator_multimodel_history_verifies_cleanly_and_catches_rogue_step(self) -> None:
		ops = self._ag_ops()
		self._write_ag_db(self.parent_id, ['gemini-4-carbon', 'gemini-4-neon', 'gemini-4-carbon'], ['Orchestrator (Carbon High / Neon Medium)'], [101, 102])
		primary = ExecutorMetadataReader(self.root, self.parent_id, role='primary', backend=self.backend, _ops=ops).run()
		self.assertEqual(primary['verification']['status'], 'verified')
		self.assertTrue(primary['observed']['dual_model'])
		self.assertEqual(primary['observed']['generation_models'], ['gemini-4-carbon', 'gemini-4-neon'])
		child_ok = str(uuid.uuid4())
		self._write_ag_db(child_ok, ['gemini-4-carbon', 'gemini-4-neon'], ['Orchestrator (Carbon High / Neon Medium)'], [101, 102])
		self._register_child(child_ok, 'arch-auditor', 'inherit')
		ok_res = ExecutorMetadataReader(self.root, child_ok, role='ARCH', parent_id=self.parent_id, backend=self.backend, _ops=ops).run()
		self.assertEqual(ok_res['verification']['status'], 'verified')
		self.assertEqual(ok_res['requested']['selection'], 'inherit')
		rogue_primary = str(uuid.uuid4())
		self._write_ag_db(rogue_primary, ['gemini-4-carbon', 'claude-opus-4-6'], ['Orchestrator (Carbon High / Neon Medium)'], [101, 202])
		rogue_res = ExecutorMetadataReader(self.root, rogue_primary, role='primary', backend=self.backend, _ops=ops).run()
		self.assertEqual(rogue_res['verification']['status'], 'mismatch')
		rogue_child = str(uuid.uuid4())
		self._write_ag_db(rogue_child, ['gemini-4-carbon', 'claude-opus-4-6'], ['Orchestrator (Carbon High / Neon Medium)'], [101, 202])
		self._register_child(rogue_child, 'self', 'inherit')
		rc_res = ExecutorMetadataReader(self.root, rogue_child, role='AA', parent_id=self.parent_id, backend=self.backend, _ops=ops).run()
		self.assertEqual(rc_res['verification']['status'], 'mismatch')
		obs_plain, _, _ = ag_metadata.dfh_model_metadata(self.backend, self.parent_id)
		self.assertEqual(obs_plain['orchestrator_families'], ['carbon', 'neon'])
	# @used-by :mod:`unittest`
	def test_06_fail_closed_tier_roles_reject_tiers_while_browser_flash_remains_allowed(self) -> None:
		ops = self._ag_ops()
		self._write_ag_db(self.parent_id, ['gemini-4-neon'], ['Gemini Neon (High)'])
		for role, agent, tier in (
			('ARCH', 'arch-auditor', 'pro'),
			('STRATEGIST', 'arch-strategist', 'flash'),
			('AA', 'self', 'pro'),
			('AF', 'af-worker', 'flash_lite'),
		):
			cid = str(uuid.uuid4())
			self._write_ag_db(cid, ['gemini-4-neon'], ['Gemini Neon (High)'])
			self._register_child(cid, agent, tier)
			meta = ExecutorMetadataReader(self.root, cid, role=role, parent_id=self.parent_id, backend=self.backend, _ops=ops).run()
			self.assertEqual(meta['requested']['tier'], tier, role)
			self.assertTrue(meta['requested']['tier_fail_closed'], role)
			self.assertEqual(meta['requested']['model'], tier, role)
			self.assertEqual(meta['verification']['status'], 'mismatch', role)
			self.assertEqual(meta['verification']['model'], 'mismatch', role)
		browser_cid = str(uuid.uuid4())
		self._write_ag_db(browser_cid, ['gemini-4-flash'], ['gemini-4-flash-high'])
		self._register_child(browser_cid, 'browser', 'flash')
		b_meta = ExecutorMetadataReader(self.root, browser_cid, role='browser', parent_id=self.parent_id, backend=self.backend, _ops=ops).run()
		self.assertEqual(b_meta['requested']['tier'], 'flash')
		self.assertFalse(b_meta['requested'].get('tier_fail_closed'))
		self.assertEqual(b_meta['verification']['status'], 'unverified')
		arch_explicit = str(uuid.uuid4())
		self._write_ag_db(arch_explicit, ['gemini-4-neon'], ['Gemini Neon (High)'])
		self._register_child(arch_explicit, 'arch-auditor', 'Gemini Neon (High)')
		ae_meta = ExecutorMetadataReader(self.root, arch_explicit, role='ARCH', parent_id=self.parent_id, backend=self.backend, _ops=ops).run()
		self.assertEqual(ae_meta['verification']['status'], 'verified')
	# @used-by :mod:`unittest`
	def test_07_review_prover_orchestrator_inherit_dotted_gemini_versions_and_rogue_step_without_executor_meta(self) -> None:
		from Df.Harness.Platform.Antigravity.ReviewProver import ReviewProver
		self.assertEqual(ag_wire.dfh_configuration('Gemini 3.1 Pro (High)'), {'model': 'gemini-3.1-pro', 'effort': 'high'})
		self.assertTrue(ag_wire.dfh_generation_matches_executor('gemini-3.1-pro', 'Gemini 3.1 Pro (High)'))
		self.assertTrue(ag_wire.dfh_generation_matches_executor('gemini-3.1-pro', 'Orchestrator (Gemini 3.1 Pro High / Gemini 3.1 Flash Medium)'))
		self.assertFalse(ag_wire.dfh_generation_matches_executor('gemini-3.1-flash', 'Gemini 3.1 Pro (High)'))
		ops = self._ag_ops()
		proj = self.root / 'proj_rp'
		(proj / '\ua616/data').mkdir(parents=True)
		self._write_ag_db(self.parent_id, ['gemini-4-carbon'], ['Orchestrator (Carbon High / Neon Medium)'], [101])
		p_conn = sqlite3.connect(self.backend / 'conversations' / f'{self.parent_id}.db')
		p_conn.execute('ALTER TABLE steps ADD COLUMN step_payload BLOB')
		p_conn.execute('INSERT INTO steps VALUES(0,14,3,?,?)', (b'', self._write_user_step_blob(f'Audit {proj}')))
		p_conn.commit()
		p_conn.close()
		parent_log = self.backend / 'brain' / self.parent_id / '.system_generated/logs/transcript_full.jsonl'
		parent_log.parent.mkdir(parents=True, exist_ok=True)
		parent_log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': f'Audit {proj}'}) + '\n', encoding='utf-8')
		child_id = str(uuid.uuid4())
		self._write_ag_db(child_id, ['gemini-4-carbon', 'gemini-4-neon'], ['Orchestrator (Carbon High / Neon Medium)'], [101, 102])
		self._register_child(child_id, 'arch-auditor', 'inherit')
		child_log = self.backend / 'brain' / child_id / '.system_generated/logs/transcript_full.jsonl'
		with child_log.open('a', encoding='utf-8') as stream:
			stream.write(json.dumps({'step_index': 2, 'type': 'PLANNER_RESPONSE', 'content': '{"result":"approved"}'}) + '\n')
		s_conn = sqlite3.connect(self.backend / 'conversation_summaries.db')
		s_conn.execute('ALTER TABLE conversation_summaries ADD COLUMN workspace_uris TEXT')
		s_conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?)', (self.parent_id, '', 'primary', json.dumps([proj.as_uri()])))
		s_conn.commit()
		s_conn.close()
		proof = ReviewProver(proj, self.parent_id, child_id, backend=self.backend, write=False, role='ARCH', _ops=ops).run()
		self.assertEqual('verified', proof['executor_metadata']['verification']['status'])
		rogue_no_cfg = str(uuid.uuid4())
		self._write_ag_db(rogue_no_cfg, ['claude-opus-4-6', 'gemini-4-carbon'], [], [202, 101])
		self._register_child(rogue_no_cfg, 'arch-auditor', 'inherit')
		res_nc = ExecutorMetadataReader(self.root, rogue_no_cfg, role='ARCH', parent_id=self.parent_id, backend=self.backend, _ops=ops).run()
		self.assertEqual('mismatch', res_nc['verification']['status'])
		rogue_single = str(uuid.uuid4())
		self._write_ag_db(rogue_single, ['claude-opus-4-6', 'gemini-4-neon'], ['Gemini Neon (High)'], [202, 102])
		res_sg = ExecutorMetadataReader(self.root, rogue_single, role='primary', backend=self.backend, _ops=ops).run()
		self.assertEqual('mismatch', res_sg['verification']['status'])
if '__main__' == __name__:
	unittest.main()