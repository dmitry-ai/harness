# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from unittest.mock import patch
from Df.Harness.Arch.DeadDispatchReaper import DeadDispatchReaper
from Df.Harness.Arch.DispatchAborter import DispatchAborter
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewStore import ReviewStore
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
# 2027-01-01
# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
# https://github.com/dmitry-ai/harness/issues/1609
from Df.Harness.Platform.Antigravity.ParentBindingSpecification import ParentBindingSpecification
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.path_resolve import dfh_load_registry
from agent_tools import metrics as _ag_metrics
import atexit
import hashlib
import json
import shutil
import sqlite3
import tempfile
import unittest
# 2026-12-31
# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
# https://github.com/dmitry-ai/harness/issues/1576
class T234(unittest.TestCase):
	_FX: dict[str, tuple[Path, str, str, dict[str, Any]]] = {}
	_ISS = 'https://github.com/example-test/sandbox/issues/1576'
	_PAR = '11111111-1111-4111-8111-111111111111'
	_REV = '22222222-2222-4222-8222-222222222222'
	_REV2 = '33333333-3333-4333-8333-333333333333'
	_SPEC = '# Problem\n1. Pending check.\n\n## Architecture (Software Design Patterns)\n\n### Pattern 1: Facade\n- **Pattern:** Facade\n- **Category:** Structural\n- **Intent:** Encapsulate dispatch abort.\n- **Participants:** `scripts/Df/Harness/Arch/ReviewStore.py`\n- **Collaboration:** `ReviewStore` delegates to `DeadDispatchReaper`.\n- **Consequences:** Single transaction boundary.\n'
	_TMP = Path(tempfile.mkdtemp(prefix='df_t234_')).resolve()
	# 2027-01-01
	# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
	# https://github.com/dmitry-ai/harness/issues/1609
	_WARM = (ParentBindingSpecification, SettingsLoader().run(), dfh_load_registry(), _ag_metrics, ReviewStore.prepare_package(_TMP / 'warm', _PAR, kind='design', spec_text=_SPEC, issue_url=_ISS), ReviewValidator(), VerdictDecoder)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, pkg_rel, pkg_sha, paths = self._FX['dead_cold']
		ab = DispatchAborter(root, proof_fn=self.__fail_proof)
		entry = {'issue_url': self._ISS, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': self._PAR, 'subject_kind': 'design'}
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', root / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			res = DeadDispatchReaper.try_auto_abort_dead(ab, entry, parent_id=self._PAR, ctx={'instance': 'A7', 'platform': 'antigravity'})
		self.assertTrue(isinstance(res, dict) and res.get('aborted') and self._REV == res.get('reviewer_id'))
		self.assertEqual(ReviewPackageState.ABORTED, ReviewIndexRepository.load(root)['packages'][pkg_sha]['state'])
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, pkg_rel, pkg_sha, paths = self._FX['running']
		ab = DispatchAborter(root, proof_fn=self.__fail_proof)
		entry = {'issue_url': self._ISS, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': self._PAR, 'subject_kind': 'design', 'warm_reviewer_id': self._REV}
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', root / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			self.assertIsNone(DeadDispatchReaper.try_auto_abort_dead(ab, entry, parent_id=self._PAR, ctx={'instance': 'A7', 'platform': 'antigravity'}))
		self.assertEqual(ReviewPackageState.DISPATCHED, ReviewIndexRepository.load(root)['packages'][pkg_sha]['state'])
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, pkg_rel, pkg_sha, paths = self._FX['verdict']
		ab = DispatchAborter(root, proof_fn=self.__fail_proof)
		entry = {'issue_url': self._ISS, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': self._PAR, 'subject_kind': 'design', 'warm_reviewer_id': self._REV}
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', root / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			self.assertIsNone(DeadDispatchReaper.try_auto_abort_dead(ab, entry, parent_id=self._PAR, ctx={'instance': 'A7', 'platform': 'antigravity'}))
		self.assertEqual(ReviewPackageState.DISPATCHED, ReviewIndexRepository.load(root)['packages'][pkg_sha]['state'])
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		r_live, _, _, p_live = self._FX['prepare_live']
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', r_live / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=p_live), patch('agent_tools.metrics.native_review_proof', side_effect=self.__fail_proof):
			with self.assertRaisesRegex(ValueError, 'already DISPATCHED'):
				ReviewStore.prepare_package(r_live, self._PAR, kind='design', spec_text=self._SPEC, issue_url=self._ISS, platform='antigravity', instance='A7')
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		r_dead, _, sha_dead, p_dead = self._FX['prepare_dead']
		# 2027-01-01
		# "Pre-warm lazy imports and fsync proxy in T234 and T239 tests":
		# https://github.com/dmitry-ai/harness/issues/1609
		with patch('os.fsync'), patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', r_dead / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=p_dead), patch('Df.Harness.Platform.Antigravity.ParentBindingSpecification.dfh_antigravity_paths', return_value=p_dead), patch('agent_tools.metrics.native_review_proof', side_effect=self.__fail_proof):
			res = ReviewStore.prepare_package(r_dead, self._PAR, kind='design', spec_text=self._SPEC, issue_url=self._ISS, platform='antigravity', instance='A7')
		self.assertTrue(res['valid'])
		self.assertEqual(ReviewPackageState.ABORTED, ReviewIndexRepository.load(r_dead)['packages'][sha_dead]['state'])
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		p_rows = [(0, {'payload': {'arguments': json.dumps({'agent_type': 'arch-auditor', 'message': 'Audit design-test.json sha1576'}), 'call_id': 'c1', 'name': 'spawn_agent', 'type': 'function_call'}}), (1, {'payload': {'call_id': 'c1', 'output': {'thread_id': self._REV}, 'type': 'function_call_output'}}), (2, {'payload': {'arguments': json.dumps({'agent_type': 'research', 'message': 'Inspect design-test.json sha1576'}), 'call_id': 'c2', 'name': 'spawn_agent', 'type': 'function_call'}}), (3, {'payload': {'call_id': 'c2', 'output': json.dumps({'thread_id': self._REV2}), 'type': 'function_call_output'}})]
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('codex', self._TMP / 'cx', 'default')), patch('Df.Harness.lib.codex_trace.dfh_codex_paths', return_value={'home': self._TMP / 'cx'}), patch('Df.Harness.lib.codex_trace.dfh_codex_trace', return_value=({}, self._TMP / 'r.jsonl', b'', p_rows)):
			got = DeadDispatchReaper.discover_reviewer_id(self._PAR, ('ꘖ/data/arch-reviews/packages/design-test.json', 'sha1576'), platform='codex', instance='default')
		self.assertEqual(self._REV, got)
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		db_p = self._TMP / 'oc_db.sqlite'
		p_msgs = [{'id': 'm1'}]
		p_parts = {'m1': [{'data': {'name': 'subagent', 'state': {'input': {'agent': 'arch-auditor', 'prompt': 'Audit design-test.json sha1576'}, 'metadata': {'sessionID': 'ses_arch_rev'}, 'status': 'completed'}}, 'type': 'tool'}, {'data': {'name': 'subagent', 'state': {'input': {'agent': 'research', 'prompt': 'Read design-test.json sha1576'}, 'metadata': {'sessionID': 'ses_other'}, 'status': 'completed'}}, 'type': 'tool'}, {'data': {'name': 'subagent', 'state': {'input': {'agent': 'arch-auditor', 'prompt': 'Audit design-test.json sha1576'}, 'metadata': {'sessionID': 'ses_err'}, 'status': 'error'}}, 'type': 'tool'}]}
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('opencode', db_p, 'main')), patch('Df.Harness.lib.oc_db.dfh_oc_paths', return_value={'db_path': str(db_p)}), patch('Df.Harness.lib.oc_db.dfh_oc_session_messages_and_parts', return_value=({}, p_msgs, p_parts)) as m_load:
			got = DeadDispatchReaper.discover_reviewer_id('SES_PARENT_MIXED', ('ꘖ/data/arch-reviews/packages/design-test.json', 'sha1576'), platform='opencode', instance='main')
		self.assertEqual('ses_arch_rev', got)
		m_load.assert_called_once_with(db_p, 'ses_parent_mixed')
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		_, pkg_rel, pkg_sha, paths = self._FX['ag_readable']
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', self._TMP / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			got = DeadDispatchReaper.discover_reviewer_id(self._PAR, (pkg_rel, pkg_sha), platform='antigravity', instance='A7')
		self.assertEqual(self._REV, got)
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`T234.t1()`
	# @used-by :meth:`T234.t2()`
	# @used-by :meth:`T234.t3()`
	# @used-by :meth:`T234.t4()`
	# @used-by :meth:`T234.t5()`
	@staticmethod
	def __fail_proof(*_args: Any, **_kw: Any) -> dict[str, Any]:
		raise ValueError('crashed')
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`T234._seed_all()`
	@classmethod
	def __seed_ag_readable(cls, base: Path) -> tuple[Path, str, str, dict[str, Any]]:
		pkg_rel, pkg_sha = ('ꘖ/data/arch-reviews/packages/design-test.json', 'sha-ag-read')
		child_bytes = (json.dumps({'content': f'Audit {pkg_rel} {pkg_sha}', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n').encode('utf-8')
		paths = cls.__seed_logs(base, ('other-pkg.json', 'other-sha'), child_bytes, ('IDLE', 0))
		return (base, pkg_rel, pkg_sha, paths)
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`T234.__seed_verdict()`
	# @used-by :meth:`T234._seed_all()`
	@classmethod
	def __seed_case(cls, base: Path, child_bytes: bytes, status: str='IDLE', not_idle: int=0) -> tuple[Path, str, str, dict[str, Any]]:
		root, pkg_rel = (base / 'proj', 'ꘖ/data/arch-reviews/packages/design-test.json')
		pkg_p = root / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		raw = json.dumps({'issue_url': cls._ISS, 'review_mode': 'falsifier', 'schema_version': 1, 'subject_kind': 'design'}).encode('utf-8')
		pkg_p.write_bytes(raw)
		sha = hashlib.sha256(raw).hexdigest()
		entry = {'issue_url': cls._ISS, 'package': pkg_rel, 'package_sha256': sha, 'parent_id': cls._PAR, 'scope_key': ReviewPackageState.scope_key(cls._PAR, cls._ISS, 'design'), 'state': ReviewPackageState.DISPATCHED, 'subject_kind': 'design'}
		ReviewIndexRepository.locked_update(root, lambda cur: (cur.setdefault('packages', {}).__setitem__(sha, entry) or cur, True))
		return (root, pkg_rel, sha, cls.__seed_logs(base, (pkg_rel, sha), child_bytes, (status, not_idle)))
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`T234.__seed_ag_readable()`
	# @used-by :meth:`T234.__seed_case()`
	@classmethod
	def __seed_logs(cls, base: Path, pkg: tuple[str, str], child_bytes: bytes, state: tuple[str, int]) -> dict[str, Any]:
		brain, db_p = (base / 'brain', base / 'conversations.db')
		conn = sqlite3.connect(db_p)
		try:
			conn.execute('PRAGMA synchronous=OFF')
			conn.execute('PRAGMA journal_mode=MEMORY')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?)', (cls._REV, cls._PAR, 'arch-auditor', state[0], state[1]))
			conn.commit()
		finally:
			conn.close()
		p_log = brain / cls._PAR / '.system_generated/logs/transcript_full.jsonl'
		c_log = brain / cls._REV / '.system_generated/logs/transcript_full.jsonl'
		p_log.parent.mkdir(parents=True, exist_ok=True)
		c_log.parent.mkdir(parents=True, exist_ok=True)
		p_row = {'step_index': 1, 'tool_calls': [{'args': {'Prompt': f'Audit {pkg[0]} {pkg[1]}', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}
		p_res = {'content': f'{{"conversationId": "{cls._REV}"}}', 'step_index': 2, 'type': 'GENERIC'}
		p_log.write_text(json.dumps(p_row) + '\n' + json.dumps(p_res) + '\n', encoding='utf-8')
		c_log.write_bytes(child_bytes)
		return {'brain_dir': str(brain), 'conversations_db': str(db_p)}
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`T234._seed_all()`
	@classmethod
	def __seed_oc_db(cls, db_p: Path) -> None:
		conn = sqlite3.connect(db_p)
		try:
			conn.execute('PRAGMA synchronous=OFF')
			conn.execute('PRAGMA journal_mode=MEMORY')
			conn.execute('CREATE TABLE session_v2 (id TEXT, parent_id TEXT)')
			conn.execute('INSERT INTO session_v2 VALUES (?, ?)', ('ses_parent_mixed', ''))
			conn.commit()
		finally:
			conn.close()
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by :meth:`T234._seed_all()`
	@classmethod
	def __seed_verdict(cls, base: Path) -> tuple[Path, str, str, dict[str, Any]]:
		root, pkg_rel, sha, paths = cls.__seed_case(base, b'')
		receipt = {'arch_review_input': 1, 'package': pkg_rel, 'package_sha256': sha, 'parent_id': cls._PAR, 'project_root': root.resolve().as_posix(), 'reviewer_id': cls._REV, 'verified': True}
		verdict = {'findings': [], 'invariant_checks': [{'evidence': 'ok', 'invariant': 'source_of_truth_boundary', 'status': 'satisfied'}], 'package': pkg_rel, 'package_sha256': sha, 'pattern_checks': [{'category': 'Structural', 'evidence': 'ok', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Facade'}], 'result': 'approved', 'review_mode': 'falsifier', 'schema_version': 1, 'summary': 'ok'}
		rows = [{'content': f'Audit {pkg_rel} {sha}', 'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'tool_calls': [{'args': {'CommandLine': f'python harness.py arch-review-input {Path(pkg_rel).name}'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'Command exited with code 0.\n{json.dumps(receipt)}', 'step_index': 2, 'type': 'GENERIC'}, {'content': json.dumps(verdict), 'step_index': 3, 'type': 'PLANNER_RESPONSE'}]
		(Path(paths['brain_dir']) / cls._REV / '.system_generated/logs/transcript_full.jsonl').write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		return (root, pkg_rel, sha, paths)
	# 2026-12-31
	# "Enforce pending dispatched review checks with dead-reviewer auto-abort":
	# https://github.com/dmitry-ai/harness/issues/1576
	# @used-by tests/221–240/234.py
	@classmethod
	def _seed_all(cls) -> dict[str, tuple[Path, str, str, dict[str, Any]]]:
		dead = b'\x00' * 64
		for name in ('ag_readable', 'dead_cold', 'running', 'verdict', 'prepare_live', 'prepare_dead'):
			(cls._TMP / name).mkdir(parents=True, exist_ok=True)
		cls.__seed_oc_db(cls._TMP / 'oc_db.sqlite')
		return {'ag_readable': cls.__seed_ag_readable(cls._TMP / 'ag_readable'), 'dead_cold': cls.__seed_case(cls._TMP / 'dead_cold', dead), 'prepare_dead': cls.__seed_case(cls._TMP / 'prepare_dead', dead), 'prepare_live': cls.__seed_case(cls._TMP / 'prepare_live', b'', status='RUNNING', not_idle=1), 'running': cls.__seed_case(cls._TMP / 'running', b'', status='RUNNING', not_idle=1), 'verdict': cls.__seed_verdict(cls._TMP / 'verdict')}
T234._FX = T234._seed_all()
if '__main__' == __name__:
	unittest.main()