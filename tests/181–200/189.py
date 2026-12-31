# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from unittest.mock import patch
from Df.Harness.Arch.DispatchAborter import DispatchAborter
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
# 2026-12-31
# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
# https://github.com/dmitry-ai/harness/issues/1455
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Arch.VerdictDecoder import VerdictDecoder
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
from Df.Harness.lib.ag_inputs import dfh_find_crashed_subagent_invocations, dfh_find_subagent_invocations
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.trace_common import dfh_read_crashed_jsonl_objects
# 2026-12-31
# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
# https://github.com/dmitry-ai/harness/issues/1455
import atexit
import hashlib
import json
import shutil
import sqlite3
import tempfile
import unittest
# 2026-12-30
# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
# https://github.com/dmitry-ai/harness/issues/1419
class T189(unittest.TestCase):
	_FX: dict[str, tuple[Path, str, dict[str, Any]]] = {}
	_PAR = '11111111-1111-4111-8111-111111111111'
	_REV = '22222222-2222-4222-8222-222222222222'
	# 2026-12-31
	# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
	# https://github.com/dmitry-ai/harness/issues/1455
	_TMP = Path(tempfile.mkdtemp(prefix='df_t189_')).resolve()
	_WARM = (dfh_load_registry(), ReviewValidator(), VerdictDecoder)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root, pkg_rel, paths = self._FX['t1']
		ab = DispatchAborter(root, proof_fn=self.__fail_proof)
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', root / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			res = ab.abort(pkg_rel, parent_id=self._PAR, reviewer_id=self._REV, reason='power outage')
		self.assertTrue(res['aborted'])
		self.assertEqual('crashed_trace', res['evidence_mode'])
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root, pkg_rel, paths = self._FX['t2']
		ab = DispatchAborter(root, proof_fn=self.__fail_proof)
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', root / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			res = ab.abort(pkg_rel, parent_id=self._PAR, reviewer_id=self._REV, reason='tail NUL corruption')
		self.assertTrue(res['aborted'])
		self.assertEqual('crashed_trace', res['evidence_mode'])
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root, pkg_rel, paths = self._FX['t3']
		ab = DispatchAborter(root, proof_fn=self.__fail_proof)
		with patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', root / 'ag', 'A7')), patch('Df.Harness.lib.ag_inputs.dfh_antigravity_paths', return_value=paths):
			with self.assertRaisesRegex(ValueError, 'schema-valid verdict'):
				ab.abort(pkg_rel, parent_id=self._PAR, reviewer_id=self._REV, reason='tail NUL after verdict')
		c_log = Path(paths['brain_dir']) / self._REV / '.system_generated/logs/transcript_full.jsonl'
		with patch('Df.Harness.lib.trace_common.dfh_read_jsonl_objects', side_effect=PermissionError('locked')), self.assertRaises(PermissionError):
			dfh_read_crashed_jsonl_objects(c_log)
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		p_cmd = [{'step_index': 1, 'tool_calls': [{'args': {'Prompt': 'Audit pkg-A', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'Command exited with code 0.\n{self._REV}', 'step_index': 2, 'type': 'GENERIC'}]
		self.assertEqual(([], []), dfh_find_crashed_subagent_invocations(p_cmd, self._REV, 'arch-auditor'))
		p_par = [{'step_index': 1, 'tool_calls': [{'args': {'Prompt': 'Audit pkg-A', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}, {'args': {'Prompt': 'Audit pkg-B', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'{{"conversationId": "{self._REV}"}}', 'step_index': 2, 'type': 'GENERIC'}]
		self.assertEqual(([], []), dfh_find_crashed_subagent_invocations(p_par, self._REV, 'arch-auditor'))
		p_one = [{'step_index': 1, 'tool_calls': [{'args': {'Prompt': 'Audit pkg-A', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'{{"conversationId": "{self._REV}"}}', 'step_index': 2, 'type': 'GENERIC'}]
		self.assertEqual(([], []), dfh_find_subagent_invocations(p_one, self._REV, 'arch-auditor', ''))
		self.assertEqual(1, len(dfh_find_crashed_subagent_invocations(p_one, self._REV, 'arch-auditor')[0]))
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :meth:`T189.t1()`
	# @used-by :meth:`T189.t2()`
	# @used-by :meth:`T189.t3()`
	@staticmethod
	def __fail_proof(*_args: Any, **_kw: Any) -> dict[str, Any]:
		raise ValueError('crashed')
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :meth:`T189.__seed_verdict_prefix()`
	# @used-by :meth:`T189._seed_all()`
	@classmethod
	def __seed_env(cls, base: Path, child_bytes: bytes) -> tuple[Path, str, dict[str, Any]]:
		root, pkg_rel = (base / 'proj', 'ꘖ/data/arch-reviews/packages/code_diff-test.json')
		pkg_p = root / pkg_rel
		pkg_p.parent.mkdir(parents=True, exist_ok=True)
		pkg_raw = json.dumps({'issue_url': 'https://github.com/dmitry-ai/harness/issues/1419', 'review_mode': 'falsifier', 'schema_version': 1, 'subject_kind': 'code_diff'}).encode('utf-8')
		pkg_p.write_bytes(pkg_raw)
		pkg_sha = hashlib.sha256(pkg_raw).hexdigest()
		entry = {'issue_url': 'https://github.com/dmitry-ai/harness/issues/1419', 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': cls._PAR, 'state': ReviewPackageState.DISPATCHED, 'subject_kind': 'code_diff'}
		ReviewIndexRepository.locked_update(root, lambda cur: (cur.setdefault('packages', {}).__setitem__(pkg_sha, entry) or cur, True))
		return (root, pkg_rel, cls.__seed_logs(base, pkg_rel, pkg_sha, child_bytes))
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :meth:`T189.__seed_env()`
	@classmethod
	def __seed_logs(cls, base: Path, pkg_rel: str, pkg_sha: str, child_bytes: bytes) -> dict[str, Any]:
		brain, db_p = (base / 'brain', base / 'conversations.db')
		conn = sqlite3.connect(db_p)
		try:
			# 2026-12-31
			# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
			# https://github.com/dmitry-ai/harness/issues/1455
			conn.execute('PRAGMA synchronous=OFF')
			conn.execute('PRAGMA journal_mode=MEMORY')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER)')
			conn.execute('INSERT INTO conversation_summaries VALUES (?, ?, ?, ?, ?)', (cls._REV, cls._PAR, 'arch-auditor', 'IDLE', 0))
			conn.commit()
		finally:
			conn.close()
		p_log = brain / cls._PAR / '.system_generated/logs/transcript_full.jsonl'
		c_log = brain / cls._REV / '.system_generated/logs/transcript_full.jsonl'
		p_log.parent.mkdir(parents=True, exist_ok=True)
		c_log.parent.mkdir(parents=True, exist_ok=True)
		p_row = {'step_index': 1, 'tool_calls': [{'args': {'Prompt': f'Audit {pkg_rel} {pkg_sha}', 'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}
		p_res = {'content': f'{{"conversationId": "{cls._REV}"}}', 'step_index': 2, 'type': 'GENERIC'}
		p_log.write_text(json.dumps(p_row) + '\n' + json.dumps(p_res) + '\n', encoding='utf-8')
		c_log.write_bytes(child_bytes)
		return {'brain_dir': str(brain), 'conversations_db': str(db_p)}
	# 2026-12-30
	# "Allow DispatchAborter to abort crashed Antigravity reviewers with NUL-corrupted transcripts":
	# https://github.com/dmitry-ai/harness/issues/1419
	# @used-by :meth:`T189._seed_all()`
	@classmethod
	def __seed_verdict_prefix(cls, base: Path) -> tuple[Path, str, dict[str, Any]]:
		root, pkg_rel, paths = cls.__seed_env(base, b'')
		pkg_sha = hashlib.sha256((root / pkg_rel).read_bytes()).hexdigest()
		receipt = {'arch_review_input': 1, 'package': pkg_rel, 'package_sha256': pkg_sha, 'parent_id': cls._PAR, 'project_root': root.resolve().as_posix(), 'reviewer_id': cls._REV, 'verified': True}
		verdict = {'findings': [], 'invariant_checks': [{'evidence': 'ok', 'invariant': 'source_of_truth_boundary', 'status': 'satisfied'}], 'package': pkg_rel, 'package_sha256': pkg_sha, 'pattern_checks': [{'category': 'Structural', 'evidence': 'ok', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Facade'}], 'result': 'approved', 'review_mode': 'falsifier', 'schema_version': 1, 'summary': 'ok'}
		rows = [{'content': f'Audit {pkg_rel} {pkg_sha}', 'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'tool_calls': [{'args': {'CommandLine': f'python harness.py arch-review-input {Path(pkg_rel).name}'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'Command exited with code 0.\n{json.dumps(receipt)}', 'step_index': 2, 'type': 'GENERIC'}, {'content': json.dumps(verdict), 'step_index': 3, 'type': 'PLANNER_RESPONSE'}]
		c_log = Path(paths['brain_dir']) / cls._REV / '.system_generated/logs/transcript_full.jsonl'
		c_log.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8') + (b'\x00' * 32))
		return (root, pkg_rel, paths)
	# 2026-12-31
	# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
	# https://github.com/dmitry-ai/harness/issues/1455
	# @used-by tests/181–200/189.py
	@classmethod
	def _seed_all(cls) -> dict[str, tuple[Path, str, dict[str, Any]]]:
		p2 = json.dumps({'content': 'working...', 'step_index': 1, 'type': 'PLANNER_RESPONSE'}).encode('utf-8') + b'\n' + (b'\x00' * 64)
		for name in ('t1', 't2', 't3'):
			(cls._TMP / name).mkdir(parents=True, exist_ok=True)
		return {'t1': cls.__seed_env(cls._TMP / 't1', b'\x00' * 128), 't2': cls.__seed_env(cls._TMP / 't2', p2), 't3': cls.__seed_verdict_prefix(cls._TMP / 't3')}
T189._FX = T189._seed_all()
if '__main__' == __name__:
	unittest.main()