# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add nested-workspace tracking suite and Producer-Consumer round-trip invariant matrix": https://github.com/dmitry-ai/harness/issues/600
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID = '66666666-7777-4888-8999-aaaaaaaaaaa1'
# @used-by :meth:`NestedWorkspaceTrackingTests.test_02_pre_invocation_e2e_initializes_empty_nested_project_without_ancestor_writes()`
def _seed_nested_pre_invocation_env(base: Path) -> tuple[Path, Path, Path, Path]:
	ancestor = base / 'Software'
	(ancestor / '\ua616/data/turns').mkdir(parents=True)
	(ancestor / '\ua66e').mkdir(parents=True)
	child = ancestor / 'Vendor/App'
	child.mkdir(parents=True)
	(child / '.md').write_text('', encoding='utf-8')
	ag_home = base / 'ag_home'
	backend = ag_home / '.gemini/antigravity'
	proj_dir = ag_home / '.gemini/config/projects'
	(backend / 'conversations').mkdir(parents=True)
	proj_dir.mkdir(parents=True)
	(proj_dir / 'nested-app.json').write_text(json.dumps({'id': 'nested-app', 'name': 'Vendor App', 'projectResources': {'resources': [{'folderUri': child.as_uri()}]}}), encoding='utf-8')
	tx = backend / 'brain' / CID / '.system_generated/logs/transcript_full.jsonl'
	tx.parent.mkdir(parents=True)
	tx.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Configure nested app'}) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (CID, '', json.dumps([child.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (_wire(19, _wire(2, b'Configure nested app')),))
		conn.commit()
	return (ancestor, child, backend, tx)
# @used-by :meth:`NestedWorkspaceTrackingTests.test_02_pre_invocation_e2e_initializes_empty_nested_project_without_ancestor_writes()`
def _snapshot_tree_files(root: Path) -> set[str]:
	found: set[str] = set()
	for sub in ('\ua616', '\ua66e'):
		base = root / sub
		if base.is_dir():
			found.update((p.relative_to(root).as_posix() for p in base.rglob('*') if p.is_file()))
	return found
# @used-by :func:`_seed_nested_pre_invocation_env()`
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
class NestedWorkspaceTrackingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_nested_registered_project_under_marker_bearing_ancestor_without_overrides(self) -> None:
		from Df.Harness.lib.path_resolve import dfh_is_tracked_workspace, dfh_load_registry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ancestor = base / 'Software'
			(ancestor / '\ua616/data/turns').mkdir(parents=True)
			(ancestor / '\ua66e').mkdir(parents=True)
			child = ancestor / 'Vendor/App'
			child.mkdir(parents=True)
			unreg = ancestor / 'Vendor/Unregistered'
			unreg.mkdir(parents=True)
			proj_dir = base / 'ag_projects'
			proj_dir.mkdir(parents=True)
			(proj_dir / 'app-proj.json').write_text(json.dumps({'id': 'app-proj', 'name': 'Vendor App', 'projectResources': {'resources': [{'folderUri': child.as_uri()}]}}), encoding='utf-8')
			reg = dfh_load_registry()
			self.assertEqual((False, child), dfh_is_tracked_workspace(child, registry=reg, projects_dirs=()))
			self.assertEqual((True, child), dfh_is_tracked_workspace(child, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((False, unreg), dfh_is_tracked_workspace(unreg, registry=reg, projects_dirs=(proj_dir,)))
			self.assertEqual((True, ancestor), dfh_is_tracked_workspace(ancestor, registry=reg, projects_dirs=()))
	# @used-by :mod:`unittest`
	def test_02_pre_invocation_e2e_initializes_empty_nested_project_without_ancestor_writes(self) -> None:
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			ancestor, child, backend, tx = _seed_nested_pre_invocation_env(Path(td).resolve())
			before = _snapshot_tree_files(ancestor)
			payload = {'conversationId': CID, 'cwd': str(child), 'transcriptPath': str(tx)}
			res = check_pre_invocation.evaluate_pre_invocation_payload(payload, backend_override=backend)
			self.assertNotEqual('terminate', res.get('terminationBehavior'), res)
			steps = res.get('injectSteps') or []
			self.assertTrue(steps, res)
			msg = str(((steps[0].get('systemMessage') or {}).get('systemMessage')) or '')
			self.assertIn('turn-begin initialized', msg)
			self.assertIn(f'conversation_id={CID}', msg)
			self.assertIn('answer_prepare_cmd=', msg)
			self.assertEqual(before, _snapshot_tree_files(ancestor))
			self.assertTrue(list((child / '\ua616/data/turns').glob('*.json')))
			self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload(payload, backend_override=backend))
if '__main__' == __name__:
	unittest.main()
