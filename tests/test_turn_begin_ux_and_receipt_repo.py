# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from argparse import Namespace
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import os
import re
import shlex
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID = '11111111-2222-4333-8444-555555555555'
OTHER_CID = '99999999-8888-4777-8666-555555555555'
# @used-by :func:`_seed_ag_turn()`
def _wire(field: int, payload: bytes) -> bytes:
	out = bytearray()
	for val in ((field << 3) | 2, len(payload)):
		while True:
			b = val & 127
			val >>= 7
			out.append(b | 128 if val else b)
			if not val:
				break
	return bytes(out) + payload
# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_begin_result_and_pre_invocation_emit_conversation_id_and_runnable_command()`
# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_cli_turn_resolution_codex_context_and_multiturn_binding()`
def _seed_ag_turn(base: Path, *, prompt: str='Multiply 4879 by 3589.', second_prompt: str | None=None) -> tuple[Path, Path, Path]:
	proj = base / 'sandbox_proj'
	for rel in ('\ua616/data/turns', '\ua616/data/scratch', '\ua66e/\u227a', '\ua66e/\u227b'):
		(proj / rel).mkdir(parents=True, exist_ok=True)
	backend = base / 'ag_backend'
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	log_file = backend / 'brain' / CID / '.system_generated/logs/transcript_full.jsonl'
	log_file.parent.mkdir(parents=True, exist_ok=True)
	rows = [{'step_index': 0, 'type': 'USER_INPUT', 'content': prompt, 'created_at': '2026-12-06T15:51:37Z'}]
	last_step = 0
	if None is not second_prompt:
		rows.extend([{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'response': 'First answer.', 'created_at': '2026-12-06T15:51:40Z'}, {'step_index': 2, 'type': 'USER_INPUT', 'content': second_prompt, 'created_at': '2026-12-06T15:52:00Z'}])
		last_step = 2
	log_file.write_text('\n'.join((json.dumps(row) for row in rows)) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (CID, '', json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, last_step, 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (_wire(19, _wire(2, prompt.encode('utf-8'))),))
		if None is not second_prompt:
			conn.execute('INSERT INTO steps VALUES(1, 15, 3, 0, ?)', (_wire(2, b'First answer.'),))
			conn.execute('INSERT INTO steps VALUES(2, 14, 3, 0, ?)', (_wire(19, _wire(2, second_prompt.encode('utf-8'))),))
		conn.commit()
	return (proj, backend, log_file)
# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_cli_turn_resolution_codex_context_and_multiturn_binding()`
# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_cli_turn_resolution_stdin_standalone_and_conflicts()`
# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_receipt_repository_pure_storage_and_invariants()`
def _write_receipt(root: Path, turn_key: str, data: dict) -> Path:
	tdir = root / '\ua616/data/turns'
	tdir.mkdir(parents=True, exist_ok=True)
	p = tdir / f'{turn_key}.json'
	p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
	return p
# 2026-12-06 "Inject answer-prepare command in PreInvocation and resolve conversation via TurnReceiptRepository": https://github.com/dmitry-ai/harness/issues/555
class TurnBeginUxAndReceiptRepoTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_begin_result_and_pre_invocation_emit_conversation_id_and_runnable_command(self) -> None:
		from Df.Harness.Upwork.CliRunner import CliRunner
		from agent_tools import completion
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			proj, backend, log_file = _seed_ag_turn(Path(td).resolve())
			out = check_pre_invocation.evaluate_pre_invocation_payload({'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}, backend_override=backend)
			msg = out['injectSteps'][0]['systemMessage']['systemMessage']
			self.assertIn(f'conversation_id={CID}', msg)
			self.assertIn('answer_prepare_cmd=', msg)
			m_cmd = re.search(r'answer_prepare_cmd=(.+)\)\.$', msg)
			self.assertIsNotNone(m_cmd, msg)
			cmd_tokens = shlex.split(m_cmd.group(1), posix=True)
			self.assertIn('answer-prepare', cmd_tokens)
			self.assertIn('--response-file', cmd_tokens)
			self.assertIn('--consume-input', cmd_tokens)
			self.assertIn('--conversation', cmd_tokens)
			self.assertIn(CID, cmd_tokens)
			scratch_path = Path(cmd_tokens[cmd_tokens.index('--response-file') + 1])
			scratch_path.parent.mkdir(parents=True, exist_ok=True)
			scratch_path.write_text('4879 x 3589 = 17510731.\n', encoding='utf-8')
			self.assertEqual(CID, completion.begin(proj, CID, platform='antigravity', backend=backend).get('conversation_id'))
			cli_argv = cmd_tokens[cmd_tokens.index('answer-prepare'):]
			orig_native = completion._native
			# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_begin_result_and_pre_invocation_emit_conversation_id_and_runnable_command()`
			def _bound_native(r_p, conv=None, *, platform=None, backend=None):
				return orig_native(r_p, conv, platform=platform, backend=backend or backend_ref)
			backend_ref = backend
			with patch.object(completion, '_native', side_effect=_bound_native):
				rc = CliRunner.main(cli_argv)
			self.assertEqual(0, rc)
			self.assertFalse(scratch_path.exists())
	# @used-by :mod:`unittest`
	def test_cli_turn_resolution_codex_context_and_multiturn_binding(self) -> None:
		from Df.Harness.Upwork.CliRunner import CliRunner
		from Df.Harness.lib import completion_commands as cc
		from agent_tools import completion, runtime
		with tempfile.TemporaryDirectory() as td:
			proj, backend, _ = _seed_ag_turn(Path(td).resolve(), second_prompt='Second turn question.')
			tk2 = completion.begin(proj, CID, platform='antigravity', backend=backend)['turn_key']
			tk1 = hashlib.sha256(b'stale-turn-1').hexdigest()[:40]
			_write_receipt(proj, tk1, {'key': tk1, 'project_root': str(proj), 'platform': 'antigravity', 'conversation_id': CID, 'role': 'primary', 'status': 'open'})
			scratch2 = proj / f'\ua616/data/scratch/answer-{tk2}.md'
			scratch2.write_text('Second turn result.\n', encoding='utf-8')
			scratch1 = proj / f'\ua616/data/scratch/answer-{tk1}.md'
			scratch1.write_text('Stale turn result.\n', encoding='utf-8')
			orig_native = completion._native
			# @used-by :meth:`TurnBeginUxAndReceiptRepoTests.test_cli_turn_resolution_codex_context_and_multiturn_binding()`
			def _bound_native(r_p, conv=None, *, platform=None, backend=None):
				return orig_native(r_p, conv, platform=platform, backend=backend or backend_ref)
			backend_ref = backend
			with runtime.using(platform='codex'):
				ns_ctx = Namespace(command='answer-prepare', project=proj, conversation=None, turn_key=tk2, response_file=scratch2, platform=None)
				with self.assertRaisesRegex(ValueError, 'platform'):
					cc._resolve_cli_turn_context(ns_ctx, {})
			tk_cx = hashlib.sha256(b'codex-other').hexdigest()[:40]
			_write_receipt(proj, tk_cx, {'key': tk_cx, 'project_root': str(proj), 'platform': 'codex', 'conversation_id': 'codex-other', 'role': 'primary', 'status': 'open'})
			with patch.dict(os.environ, {'CODEX_THREAD_ID': 'codex-active'}):
				ns_cx = Namespace(command='answer-prepare', project=proj, conversation=None, turn_key=None, response_file=proj / f'\ua616/data/scratch/answer-{tk_cx}.md', platform='codex')
				with self.assertRaisesRegex(ValueError, 'Conflicting'):
					cc._resolve_cli_turn_context(ns_cx, {})
			with patch.object(completion, '_native', side_effect=_bound_native):
				with self.assertRaisesRegex(ValueError, 'does not match active native turn'):
					completion.check_answer(proj, 'Stale answer.\n', CID, platform='antigravity', backend=backend, expected_turn_key=tk1)
				with self.assertRaisesRegex(ValueError, 'does not match active native turn'):
					completion.prepare(proj, 'Stale answer.\n', CID, platform='antigravity', backend=backend, expected_turn_key=tk1)
				self.assertNotEqual(0, CliRunner.main(['answer-prepare', str(proj), '--response-file', str(scratch1), '--platform', 'antigravity']))
				self.assertEqual(0, CliRunner.main(['answer-check', str(proj), '--response-file', str(scratch2), '--platform', 'antigravity']))
				self.assertEqual(0, CliRunner.main(['answer-prepare', str(proj), '--response-file', str(scratch2), '--consume-input', '--platform', 'antigravity']))
			self.assertFalse(scratch2.exists())
	# @used-by :mod:`unittest`
	def test_cli_turn_resolution_stdin_standalone_and_conflicts(self) -> None:
		from Df.Harness.lib import completion_commands as cc
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			k1, k2 = (hashlib.sha256(b'cli-k1').hexdigest()[:40], hashlib.sha256(b'cli-k2').hexdigest()[:40])
			_write_receipt(proj, k1, {'key': k1, 'project_root': str(proj), 'platform': 'antigravity', 'conversation_id': CID, 'role': 'primary', 'status': 'open'})
			ns_stdin = Namespace(command='answer-check', project=proj, conversation=None, turn_key=k1, response_file=Path('-'), platform='antigravity')
			self.assertEqual((CID, k1), cc._resolve_cli_turn_context(ns_stdin, {}))
			ns_standalone = Namespace(command='answer-check', project=proj, conversation=None, turn_key=None, response_file=proj / f'\ua616/data/scratch/answer-{k2}.md', platform='antigravity')
			self.assertEqual((None, None), cc._resolve_cli_turn_context(ns_standalone, {}))
			ns_conflict_keys = Namespace(command='answer-prepare', project=proj, conversation=None, turn_key=k1, response_file=proj / f'\ua616/data/scratch/answer-{k2}.md', platform='antigravity')
			with self.assertRaisesRegex(ValueError, 'Conflicting turn keys'):
				cc._resolve_cli_turn_context(ns_conflict_keys, {})
			ns_conflict_conv = Namespace(command='answer-prepare', project=proj, conversation=OTHER_CID, turn_key=k1, response_file=proj / 'draft.md', platform='antigravity')
			with self.assertRaisesRegex(ValueError, 'Conflicting conversation'):
				cc._resolve_cli_turn_context(ns_conflict_conv, {})
	# @used-by :mod:`unittest`
	def test_native_scan_missing_conversation_preserves_refusal_and_adds_hint(self) -> None:
		from Df.Harness.lib.completion_core import dfh_native_scan
		with tempfile.TemporaryDirectory() as td:
			with self.assertRaises(ValueError) as ctx:
				dfh_native_scan(Path(td).resolve(), None, platform='antigravity')
			err = str(ctx.exception)
			self.assertIn('Select the actual current native conversation; no summary or neighbouring chat fallback', err)
			self.assertIn('--conversation', err)
			self.assertIn('--turn-key', err)
			self.assertIn('answer-prepare and answer-check', err)
			self.assertNotIn('python harness.py', err)
			self.assertNotIn('\ua616/data/scratch/', err)
	# @used-by :mod:`unittest`
	def test_receipt_repository_pure_storage_and_invariants(self) -> None:
		from Df.Harness.Completion.TurnReceiptRepository import TurnReceiptRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, other = (base / 'proj_a', base / 'proj_b')
			proj.mkdir()
			other.mkdir()
			k1, k2 = (hashlib.sha256(b'k1').hexdigest()[:40], hashlib.sha256(b'k2').hexdigest()[:40])
			repo = TurnReceiptRepository(proj)
			self.assertFalse(hasattr(repo, 'resolve_for_cli'))
			self.assertFalse(hasattr(repo, 'usage_hint'))
			self.assertFalse(repo.exists(k1))
			with self.assertRaisesRegex(ValueError, 'Missing turn receipt'):
				repo.resolve_conversation_id(k1, expected_platform='antigravity')
			bad_p = proj / f'\ua616/data/turns/{k1}.json'
			bad_p.parent.mkdir(parents=True, exist_ok=True)
			bad_p.write_text('{corrupt', encoding='utf-8')
			with self.assertRaises(ValueError):
				repo.resolve_conversation_id(k1, expected_platform='antigravity')
			base_rec = {'key': k1, 'project_root': str(proj), 'platform': 'antigravity', 'conversation_id': CID, 'role': 'primary', 'status': 'open'}
			for mutated in ({**base_rec, 'key': k2}, {**base_rec, 'project_root': str(other)}, {**base_rec, 'status': 'handed_off'}, {**base_rec, 'status': 'delivered'}, {**base_rec, 'platform': ''}, {**base_rec, 'platform': 'codex'}, {**base_rec, 'role': 'child'}, {**base_rec, 'conversation_id': 'not-a-uuid'}):
				_write_receipt(proj, k1, mutated)
				with self.assertRaises(ValueError):
					repo.resolve_conversation_id(k1, expected_platform='antigravity')
			_write_receipt(proj, k1, base_rec)
			self.assertTrue(repo.exists(k1))
			self.assertEqual(CID, repo.resolve_conversation_id(k1, expected_platform='antigravity'))
			self.assertEqual({'turn_key': k1, 'conversation_id': CID, 'platform': 'antigravity', 'status': 'open'}, repo.find_active_receipt(k1, expected_platform='antigravity'))
if '__main__' == __name__:
	unittest.main()