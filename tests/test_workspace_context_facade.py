# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID = '55555555-6666-4777-8888-999999999991'
CHILD_CID = '55555555-6666-4777-8888-999999999992'
# @used-by :meth:`WorkspaceContextFacadeTests.test_01_resolve_pre_invocation_and_hook_context_agree_on_nested_and_file_uri()`
# @used-by :meth:`WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
def _seed_nested_env(base: Path) -> tuple[Path, Path, Path, Path]:
	ancestor = base / 'Software'
	(ancestor / '\ua616/data/turns').mkdir(parents=True)
	(ancestor / '\ua66e').mkdir(parents=True)
	child = ancestor / 'Vendor/App'
	child.mkdir(parents=True)
	backend = base / 'ag_home/.gemini/antigravity'
	(backend / 'conversations').mkdir(parents=True)
	proj_dir = base / 'ag_home/.gemini/config/projects'
	proj_dir.mkdir(parents=True)
	(proj_dir / 'proj-app.json').write_text(json.dumps({'id': 'proj-app', 'projectResources': {'resources': [{'folderUri': child.as_uri()}]}}), encoding='utf-8')
	tx = backend / 'brain' / CID / '.system_generated/logs/transcript_full.jsonl'
	tx.parent.mkdir(parents=True)
	tx.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'hello'}) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?)', (CID, '', json.dumps([child.as_uri()])))
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?)', (CHILD_CID, CID, json.dumps([child.as_uri()])))
		conn.commit()
	return (ancestor, child, backend, tx)
class WorkspaceContextFacadeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_resolve_pre_invocation_and_hook_context_agree_on_nested_and_file_uri(self) -> None:
		from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
		with tempfile.TemporaryDirectory() as td:
			_, child, backend, tx = _seed_nested_env(Path(td).resolve())
			for label, payload in (
				('plain_cwd', {'conversationId': CID, 'cwd': str(child), 'transcriptPath': str(tx)}),
				('file_uri_cwd', {'conversationId': CID, 'cwd': child.as_uri(), 'transcriptPath': str(tx)}),
				('file_uri_ws', {'conversationId': CID, 'workspacePaths': [child.as_uri()], 'transcriptPath': str(tx)}),
			):
				with self.subTest(label=label):
					err_out, pre_ctx = WorkspaceContextFacade.resolve_pre_invocation(payload, backend_override=backend)
					self.assertIsNone(err_out)
					self.assertIsNotNone(pre_ctx)
					self.assertEqual(child, pre_ctx['canon_root'])
					self.assertEqual(CID, pre_ctx['conversation_id'])
					hook_ctx = WorkspaceContextFacade.resolve_hook_context(payload, backend_override=backend)
					self.assertIsNotNone(hook_ctx)
					self.assertEqual(child, hook_ctx['canon_root'])
					self.assertEqual(CID, hook_ctx['session_id'])
					fast_ctx = WorkspaceContextFacade.resolve_hook_context(payload, backend_override=backend, allow_transcript_fast_paths=True)
					self.assertIsNotNone(fast_ctx)
					self.assertEqual(child, fast_ctx['canon_root'])
			tx_only = {'cwd': child.as_uri(), 'transcriptPath': str(tx)}
			self.assertEqual(({}, None), WorkspaceContextFacade.resolve_pre_invocation(tx_only, backend_override=backend))
			fb_ctx = WorkspaceContextFacade.resolve_hook_context(tx_only, backend_override=backend)
			self.assertIsNotNone(fb_ctx)
			self.assertEqual(CID, fb_ctx['session_id'])
			self.assertEqual(child, fb_ctx['canon_root'])
			child_pay = {'conversationId': CHILD_CID, 'cwd': str(child), 'transcriptPath': str(tx)}
			self.assertEqual((None, None), WorkspaceContextFacade.resolve_pre_invocation(child_pay, backend_override=backend))
			self.assertIsNone(WorkspaceContextFacade.resolve_hook_context(child_pay, backend_override=backend))
	# @used-by :mod:`unittest`
	def test_02_multi_instance_terminate_fast_path_and_startup_budget(self) -> None:
		from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
		from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ancestor, _, backend, tx = _seed_nested_env(base)
			inst_a, inst_b = (base / 'inst_a/.gemini/antigravity', base / 'inst_b/.gemini/antigravity')
			for bdir in (inst_a, inst_b):
				(bdir / 'conversations').mkdir(parents=True)
				(bdir / 'conversations' / f'{CID}.db').write_bytes(b'x')
			multi_cfg = {'platforms': {'antigravity': {'adapter': 'antigravity', 'instances': {'A0': {'id': 'A0', 'enabled': True, 'system_paths': {'backend_dir': str(inst_a), 'brain_dir': str(inst_a / 'brain'), 'conversations_db': str(inst_a / 'conversation_summaries.db'), 'conversations_dir': str(inst_a / 'conversations'), 'projects_dir': str(inst_a.parent / 'config/projects')}}, 'A6': {'id': 'A6', 'enabled': True, 'system_paths': {'backend_dir': str(inst_b), 'brain_dir': str(inst_b / 'brain'), 'conversations_db': str(inst_b / 'conversation_summaries.db'), 'conversations_dir': str(inst_b / 'conversations'), 'projects_dir': str(inst_b.parent / 'config/projects')}}}}}}
			err_out, pre_ctx = WorkspaceContextFacade.resolve_pre_invocation({'conversationId': CID, 'cwd': str(ancestor)}, settings_fn=lambda: multi_cfg)
			self.assertIsNone(pre_ctx)
			self.assertIsNotNone(err_out)
			self.assertEqual('terminate', err_out.get('terminationBehavior'))
			self.assertIn('exists in multiple Antigravity instances', json.dumps(err_out))
			fast_calls = {'n': 0}
			# @used-by :meth:`WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
			def _fail_settings():
				fast_calls['n'] += 1
				raise AssertionError('settings_fn must not be called on transcript fast path')
			fast_ctx = WorkspaceContextFacade.resolve_hook_context({'conversationId': CID, 'cwd': str(ancestor), 'transcriptPath': str(tx)}, allow_transcript_fast_paths=True)
			self.assertIsNotNone(fast_ctx)
			self.assertEqual(ancestor, fast_ctx['canon_root'])
			self.assertEqual(backend, fast_ctx['backend'])
			self.assertEqual(0, fast_calls['n'])
			proc = subprocess.run([sys.executable, '-I', '-X', 'importtime', str(SCRIPTS / 'check_rules_and_server_gate.py')], input=json.dumps({'toolCall': {'name': 'read_file', 'args': {'Path': str(base / 'demo.py')}}}), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
			self.assertEqual(0, proc.returncode, proc.stderr)
			mods = HookStartupBudgetSpecification.parse_importtime(proc.stderr)
			self.assertEqual([], HookStartupBudgetSpecification.evaluate_importtime('check_rules_and_server_gate.py', mods))
if '__main__' == __name__:
	unittest.main()
