# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Forward storage_root through MetricsSummarizer and platform adapter facades": https://github.com/dmitry-ai/harness/issues/719
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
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
from Df.Harness.Meta.MetricsSummarizer import MetricsSummarizer
from agent_tools import metrics
from agent_tools.platforms import antigravity, codex, opencode
_PAR_ID = '11111111-1111-4111-8111-111111111111'
_REV_ID = '33333333-3333-4333-8333-333333333333'
# @used-by :func:`_seed_codex_split_fixture()`
def _seed_split_repo(base: Path) -> tuple[Path, Path, Path, str, str]:
	client_p = base / 'projects/client_p'
	client_p.mkdir(parents=True)
	harness_h = base / 'projects/harness_h'
	repo = harness_h / '\u2c0f/\u227b/\u2655/\u26ef'
	repo.mkdir(parents=True)
	(repo / 'mod.py').write_text('x = 1\n', encoding='utf-8')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@e.com'), ('config', 'user.name', 'T'), ('add', '.'), ('commit', '-m', 'init')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	pkg = {'schema_version': 1, 'review_mode': 'falsifier', 'subject_kind': 'code_diff', 'parent_id': _PAR_ID, 'target_repo': repo.as_posix()}
	raw = (json.dumps(pkg, ensure_ascii=False, sort_keys=True) + '\n').encode('utf-8')
	sha = hashlib.sha256(raw).hexdigest()
	pkg_rel = f'\ua616/data/arch-reviews/packages/code_diff-1234567890abcdef-{sha[:16]}.json'
	(harness_h / pkg_rel).parent.mkdir(parents=True, exist_ok=True)
	(harness_h / pkg_rel).write_bytes(raw)
	(harness_h / '\ua616/data/arch-reviews/index.json').write_text(json.dumps({'packages': {sha: {'package': pkg_rel, 'state': 'DISPATCHED', 'parent_id': _PAR_ID}}}), encoding='utf-8')
	return (client_p, harness_h, repo, pkg_rel, sha)
# @used-by :meth:`MetricsStorageRootForwardingTests.test_03_unmocked_metrics_to_platform_split_root_roundtrip()`
def _seed_codex_split_fixture(base: Path) -> tuple[Path, Path, Path, str]:
	client_p, harness_h, repo, pkg_rel, sha = _seed_split_repo(base)
	cx_home = base / 'codex-home'
	sess = cx_home / 'sessions/2026/12/14'
	sess.mkdir(parents=True, exist_ok=True)
	p_path, c_path = (sess / f'{_PAR_ID}.jsonl', sess / f'{_REV_ID}.jsonl')
	prompt = f'Audit {pkg_rel} in {harness_h.as_posix()} as independent read-only falsifier.'
	receipt = {'arch_review_input': 1, 'verified': True, 'project_root': harness_h.as_posix(), 'package': pkg_rel, 'package_sha256': sha, 'parent_id': _PAR_ID, 'reviewer_id': _REV_ID}
	p_rows = [
		{'type': 'session_meta', 'payload': {'id': _PAR_ID, 'cwd': str(client_p), 'source': 'vscode'}},
		{'type': 'turn_context', 'payload': {'model': 'gpt-5-codex', 'effort': 'high', 'cwd': str(client_p)}},
		{'type': 'response_item', 'payload': {'type': 'message', 'role': 'user', 'content': [{'type': 'input_text', 'text': 'Audit'}]}},
		{'type': 'response_item', 'payload': {'type': 'function_call', 'name': 'collaboration.spawn_agent', 'call_id': 'sp1', 'arguments': json.dumps({'task_name': 'arch-auditor', 'message': prompt})}},
	]
	c_rows = [
		{'type': 'session_meta', 'payload': {'id': _REV_ID, 'cwd': str(client_p), 'source': {'subagent': {'thread_spawn': {'parent_thread_id': _PAR_ID, 'agent_path': '/root/arch-auditor'}}}}},
		{'type': 'turn_context', 'payload': {'model': 'gpt-5-codex', 'effort': 'high'}},
		{'type': 'response_item', 'payload': {'type': 'custom_tool_call', 'call_id': 'c1', 'name': 'exec', 'input': f'python harness.py arch-review-input "{harness_h}" --package "{pkg_rel}"'}},
		{'type': 'response_item', 'payload': {'type': 'custom_tool_call_output', 'call_id': 'c1', 'output': [{'type': 'input_text', 'text': json.dumps(receipt)}]}},
		{'type': 'response_item', 'payload': {'type': 'function_call', 'call_id': 'c2', 'name': 'read_file', 'arguments': json.dumps({'Path': str(repo / 'mod.py')})}},
		{'type': 'event_msg', 'payload': {'type': 'task_complete', 'last_agent_message': json.dumps({'result': 'approved', 'package': pkg_rel})}},
	]
	p_path.write_text('\n'.join((json.dumps(r) for r in p_rows)) + '\n', encoding='utf-8')
	c_path.write_text('\n'.join((json.dumps(r) for r in c_rows)) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(cx_home / 'state_1.sqlite')) as conn:
		conn.execute('CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, agent_path TEXT)')
		conn.execute('INSERT INTO threads VALUES (?,?,?)', (_PAR_ID, str(p_path), None))
		conn.execute('INSERT INTO threads VALUES (?,?,?)', (_REV_ID, str(c_path), '/root/arch-auditor'))
		conn.commit()
	return (client_p, harness_h, cx_home, pkg_rel)
class MetricsStorageRootForwardingTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_metrics_summarizer_forwards_storage_root_and_omits_when_none_or_blank(self) -> None:
		calls: list[tuple[str, tuple, dict]] = []
		class LegacyStubAdapter:
			# @used-by :meth:`MetricsStorageRootForwardingTests.test_01_metrics_summarizer_forwards_storage_root_and_omits_when_none_or_blank()`
			def native_review_proof(self, root, parent_id, reviewer_id, *, backend=None, write=True, role='AA'):
				calls.append(('legacy_prove', (root, parent_id, reviewer_id), {'backend': backend, 'write': write, 'role': role}))
				return {'ok': 'legacy'}
			# @used-by :meth:`MetricsStorageRootForwardingTests.test_01_metrics_summarizer_forwards_storage_root_and_omits_when_none_or_blank()`
			def verify_native_proof(self, root, native, package=None):
				calls.append(('legacy_verify', (root, native), {'package': package}))
				return {'ok': 'legacy_v'}
		class SplitAdapter:
			# @used-by :meth:`MetricsStorageRootForwardingTests.test_01_metrics_summarizer_forwards_storage_root_and_omits_when_none_or_blank()`
			def native_review_proof(self, root, parent_id, reviewer_id, **kw):
				calls.append(('split_prove', (root, parent_id, reviewer_id), kw))
				return {'ok': 'split', 'storage_root': kw.get('storage_root')}
			# @used-by :meth:`MetricsStorageRootForwardingTests.test_01_metrics_summarizer_forwards_storage_root_and_omits_when_none_or_blank()`
			def verify_native_proof(self, root, native, package=None, **kw):
				calls.append(('split_verify', (root, native), {'package': package, **kw}))
				return {'ok': 'split_v', 'storage_root': kw.get('storage_root')}
		with tempfile.TemporaryDirectory() as td:
			sess, store = (Path(td) / 'p', Path(td) / 'h')
			with patch('agent_tools.platforms.adapter', return_value=LegacyStubAdapter()), patch.object(MetricsSummarizer, 'resolve_target', return_value=('antigravity', None, None)):
				self.assertEqual('legacy', metrics.native_review_proof(sess, 'p1', 'r1', role='ARCH')['ok'])
				self.assertEqual('legacy', metrics.native_review_proof(sess, 'p1', 'r1', role='ARCH', storage_root='   ')['ok'])
				self.assertEqual('legacy_v', metrics.verify_native_proof(sess, {'surface': 'antigravity-ui'}, package='a.json', storage_root='')['ok'])
			with patch('agent_tools.platforms.adapter', return_value=SplitAdapter()), patch.object(MetricsSummarizer, 'resolve_target', return_value=('codex', Path(td), None)):
				res_p = metrics.native_review_proof(sess, 'p1', 'r1', role='ARCH', storage_root=store)
				self.assertEqual(store, res_p['storage_root'])
				res_v = metrics.verify_native_proof(sess, {'surface': 'codex-ui'}, package='a.json', storage_root=store)
				self.assertEqual(store, res_v['storage_root'])
	# @used-by :mod:`unittest`
	def test_02_platform_adapter_facades_forward_storage_root_and_omit_blank(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			sess, store = (Path(td) / 'p', Path(td) / 'h')
			for mod in (antigravity, codex, opencode):
				seen: list[tuple[str, bool, object]] = []
				# @used-by :meth:`MetricsStorageRootForwardingTests.test_02_platform_adapter_facades_forward_storage_root_and_omit_blank()`
				def _mk_prover(r, pid, rid, **kw):
					seen.append(('prover', 'storage_root' in kw, kw.get('storage_root')))
					return SimpleNamespace(run=lambda: {'storage_root': kw.get('storage_root')})
				# @used-by :meth:`MetricsStorageRootForwardingTests.test_02_platform_adapter_facades_forward_storage_root_and_omit_blank()`
				def _mk_verifier(r, native, package=None, **kw):
					seen.append(('verifier', 'storage_root' in kw, kw.get('storage_root')))
					return SimpleNamespace(run=lambda: {'storage_root': kw.get('storage_root')})
				with patch.object(mod, 'ReviewProver', side_effect=_mk_prover), patch.object(mod, 'ProofVerifier', side_effect=_mk_verifier):
					self.assertEqual(store, mod.native_review_proof(sess, 'p1', 'r1', role='ARCH', storage_root=store)['storage_root'])
					self.assertIsNone(mod.native_review_proof(sess, 'p1', 'r1', role='ARCH', storage_root='   ')['storage_root'])
					self.assertEqual(store, mod.verify_native_proof(sess, {'surface': 'test'}, package='pkg.json', storage_root=store)['storage_root'])
					self.assertIsNone(mod.verify_native_proof(sess, {'surface': 'test'}, package='pkg.json', storage_root='')['storage_root'])
					self.assertEqual([('prover', True, store), ('prover', False, None), ('verifier', True, store), ('verifier', False, None)], seen)
	# @used-by :mod:`unittest`
	def test_03_unmocked_metrics_to_platform_split_root_roundtrip(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			client_p, harness_h, cx_home, pkg_rel = _seed_codex_split_fixture(Path(td).resolve())
			proof = metrics.native_review_proof(client_p, _PAR_ID, _REV_ID, platform='codex', backend=cx_home, role='ARCH', storage_root=harness_h)
			self.assertEqual(client_p.as_posix(), proof.get('session_root'))
			self.assertEqual(harness_h.as_posix(), proof.get('storage_root'))
			self.assertTrue((harness_h / proof['proof']).is_file())
			self.assertFalse((client_p / '\ua616').exists())
			with patch.object(codex, 'extract_platform_homes', return_value={'C1': str(cx_home)}):
				verified = metrics.verify_native_proof(client_p, proof, package=Path(pkg_rel).name, storage_root=harness_h)
			self.assertEqual(proof['final_response_sha256'], verified['final_response_sha256'])
			self.assertFalse((client_p / '\ua616').exists())
if '__main__' == __name__:
	unittest.main()
