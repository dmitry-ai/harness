# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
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
CID = '11111111-2222-4333-8444-555555555555'
CHILD_CID = '22222222-3333-4444-8555-666666666666'
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_agent_tools_init_lazy_df_analysis()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_cli_answer_prepare_help_skips_heavy_imports_and_full_help_works()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_cli_targeted_registry_and_builtin_dispatch_skip_unrelated_heavy_modules()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_skips_heavy_imports_and_preserves_handoff()`
def _run_probe(code: str, *extra_args: str) -> dict:
	proc = subprocess.run([sys.executable, '-I', '-c', code, str(SCRIPTS.resolve()), *extra_args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return json.loads(proc.stdout)
# @used-by :func:`_seed_ag_turn()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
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
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_native_stat_fingerprint_hardens_missing_dbs_transcript_promotion_and_codex_subagents()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_fails_closed_on_missing_corrupt_or_empty_conv_db()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_respects_canonical_overlays_and_dual_repo_layouts()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_skips_heavy_imports_and_preserves_handoff()`
# @used-by :meth:`LazyStartupAndNativeReuseTests.test_prepare_once_reuses_begin_native_scan_and_invalidates_on_mutation()`
def _seed_ag_turn(base: Path, *, prompt: str='Multiply 4879 by 3589.') -> tuple[Path, Path, Path]:
	proj = base / 'sandbox_proj'
	for rel in ('\ua616/data/turns', '\ua616/data/scratch', '\ua66e/\u227a', '\ua66e/\u227b'):
		(proj / rel).mkdir(parents=True, exist_ok=True)
	backend = base / 'ag_backend'
	(backend / 'conversations').mkdir(parents=True, exist_ok=True)
	log_file = backend / 'brain' / CID / '.system_generated/logs/transcript_full.jsonl'
	log_file.parent.mkdir(parents=True, exist_ok=True)
	log_file.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': prompt, 'created_at': '2026-12-06T15:51:37Z'}) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (CID, '', json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
		conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (CHILD_CID, CID, json.dumps([proj.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'child'))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (_wire(19, _wire(2, prompt.encode('utf-8'))),))
		conn.commit()
	return (proj, backend, log_file)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
class LazyStartupAndNativeReuseTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_agent_tools_init_lazy_df_analysis(self) -> None:
		code = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'import agent_tools\n'
			'before = "agent_tools.statements" in sys.modules\n'
			'in_dir = "df_analysis" in dir(agent_tools)\n'
			'mod = agent_tools.df_analysis\n'
			'after = "agent_tools.statements" in sys.modules\n'
			'missing_err = False\n'
			'try:\n'
			'\t_ = agent_tools.no_such_attr_xyz\n'
			'except AttributeError:\n'
			'\tmissing_err = True\n'
			'print(json.dumps({"before": before, "in_dir": in_dir, "after": after, "mod": mod.__name__, "missing_err": missing_err}))\n'
		)
		out = _run_probe(code)
		self.assertFalse(out['before'])
		self.assertTrue(out['in_dir'])
		self.assertTrue(out['after'])
		self.assertEqual('agent_tools.statements', out['mod'])
		self.assertTrue(out['missing_err'])
	# @used-by :mod:`unittest`
	def test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		from Df.Harness.lib import completion_commands as cc_mod
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			proj, backend, log_file = _seed_ag_turn(Path(td).resolve())
			calls: list[int] = []
			orig_scan = TurnScanner.scan
			orig_begin_live = cc_mod._begin_live
			# @used-by :meth:`LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
			def _counted_scan(self_obj):
				calls.append(1)
				return orig_scan(self_obj)
			# @used-by :meth:`LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
			def _tick_during_begin_live(*a, **kw):
				res = orig_begin_live(*a, **kw)
				log_file.write_text(log_file.read_text(encoding='utf-8') + json.dumps({'step_index': 1, 'type': 'GENERIC', 'content': 'mid_begin'}) + '\n', encoding='utf-8')
				return res
			with patch.object(TurnScanner, 'scan', _counted_scan), patch.object(cc_mod, '_begin_live', _tick_during_begin_live):
				res = completion.prepare(proj, '4879 x 3589 = 17510731.\n', CID, platform='antigravity', backend=backend)
			self.assertTrue(res['ready'])
			self.assertEqual(2, len(calls))
			calls.clear()
			# @used-by :meth:`LazyStartupAndNativeReuseTests.test_begin_live_window_mutation_invalidates_cached_native_and_blocks_superseded_prepare()`
			def _steer_during_begin_live(*a, **kw):
				res_inner = orig_begin_live(*a, **kw)
				with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
					conn.execute('INSERT INTO steps VALUES(2, 14, 3, 0, ?)', (_wire(19, _wire(2, b'New steering request.')),))
					conn.commit()
				log_file.write_text(log_file.read_text(encoding='utf-8') + json.dumps({'step_index': 2, 'type': 'USER_INPUT', 'content': 'New steering request.', 'created_at': '2026-12-06T15:52:00Z'}) + '\n', encoding='utf-8')
				return res_inner
			with patch.object(TurnScanner, 'scan', _counted_scan), patch.object(cc_mod, '_begin_live', _steer_during_begin_live):
				with self.assertRaisesRegex(ValueError, 'changed during preparation'):
					completion.prepare(proj, '4879 x 3589 = 17510731.\n', CID, platform='antigravity', backend=backend)
			self.assertEqual(2, len(calls))
	# @used-by :mod:`unittest`
	def test_cli_answer_prepare_help_skips_heavy_imports_and_full_help_works(self) -> None:
		code = (
			'import io, json, sys\n'
			'from contextlib import redirect_stdout\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'from agent_tools.harness_cli import main\n'
			'buf = io.StringIO()\n'
			'rc = -1\n'
			'try:\n'
			'\twith redirect_stdout(buf):\n'
			'\t\tmain(["answer-prepare", "--help"])\n'
			'except SystemExit as se:\n'
			'\trc = int(se.code or 0)\n'
			'heavy = [m for m in ("Df.Harness.Completion.AnswerPreparer", "Df.Harness.Analysis.EvidenceAuditor", "Df.Harness.Runtime.SnapshotPromoter", "Df.Harness.Shadow.ReplayRunner", "agent_tools.workflow", "agent_tools.statements") if m in sys.modules]\n'
			'buf_all = io.StringIO()\n'
			'rc_all = -1\n'
			'try:\n'
			'\twith redirect_stdout(buf_all):\n'
			'\t\tmain(["--help"])\n'
			'except SystemExit as se:\n'
			'\trc_all = int(se.code or 0)\n'
			'print(json.dumps({"rc": rc, "heavy": heavy, "help": buf.getvalue(), "rc_all": rc_all, "help_all": buf_all.getvalue()}))\n'
		)
		out = _run_probe(code)
		self.assertEqual(0, out['rc'])
		self.assertEqual([], out['heavy'])
		self.assertIn('--response-file', out['help'])
		self.assertIn('--turn-key', out['help'])
		self.assertEqual(0, out['rc_all'])
		for cmd in ('answer-prepare', 'doctor', 'worktree-land', 'cli-docs'):
			self.assertIn(cmd, out['help_all'])
	# @used-by :mod:`unittest`
	def test_cli_targeted_registry_and_builtin_dispatch_skip_unrelated_heavy_modules(self) -> None:
		code_reg = (
			'import io, json, sys\n'
			'from contextlib import redirect_stdout\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'from agent_tools.harness_cli import main\n'
			'buf = io.StringIO()\n'
			'rc = -1\n'
			'try:\n'
			'\twith redirect_stdout(buf):\n'
			'\t\tmain(["worktree-status", "--help"])\n'
			'except SystemExit as se:\n'
			'\trc = int(se.code or 0)\n'
			'leaked = [m for m in ("Df.Harness.Gate.LiteOverrideCli", "Df.Harness.lib.completion_core", "agent_tools.arch.review_cli", "Df.Harness.Arch.ReviewStore", "Df.Harness.lib.cli_registry_handlers") if m in sys.modules]\n'
			'print(json.dumps({"rc": rc, "leaked": leaked, "help": buf.getvalue()}))\n'
		)
		out_reg = _run_probe(code_reg)
		self.assertEqual(0, out_reg['rc'])
		self.assertEqual([], out_reg['leaked'])
		self.assertIn('worktree-status', out_reg['help'])
		code_doc = (
			'import argparse, io, json, sys\n'
			'from contextlib import redirect_stdout\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'from Df.Harness.Upwork.CliRunner import CliRunner\n'
			'buf = io.StringIO()\n'
			'with redirect_stdout(buf):\n'
			'\trc = CliRunner(argparse.Namespace(command="doctor"), doctor_fn=lambda: {"valid": True}).run()\n'
			'leaked = [m for m in ("Df.Harness.lib.cli_domain_ops", "agent_tools.cli_registry", "Df.Harness.lib.cli_registry_defs", "Df.Harness.Gate.LiteOverrideCli", "agent_tools.arch.review_cli", "Df.Harness.Arch.ReviewStore") if m in sys.modules]\n'
			'print(json.dumps({"rc": rc, "leaked": leaked}))\n'
		)
		out_doc = _run_probe(code_doc)
		self.assertEqual(0, out_doc['rc'])
		self.assertEqual([], out_doc['leaked'])
	# @used-by :mod:`unittest`
	def test_native_stat_fingerprint_hardens_missing_dbs_transcript_promotion_and_codex_subagents(self) -> None:
		from Df.Harness.lib.completion_core import dfh_native_stat_fingerprint
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, backend, log_file = _seed_ag_turn(base)
			short_log = log_file.with_name('transcript.jsonl')
			short_log.write_text(log_file.read_text(encoding='utf-8'), encoding='utf-8')
			log_file.unlink()
			ag_native = {'platform': 'antigravity', 'primary': True, 'conversation_id': CID, 'native_backend': str(backend), 'source_file': str(short_log), 'active_turn_id': f'ag-{CID}-0', 'turns': [{'turn_id': f'ag-{CID}-0', 'delegation': {'subagent_step_count': 0}}]}
			fp1 = dfh_native_stat_fingerprint(ag_native)
			self.assertIsNotNone(fp1)
			log_file.write_text(short_log.read_text(encoding='utf-8'), encoding='utf-8')
			fp2 = dfh_native_stat_fingerprint(ag_native)
			self.assertIsNotNone(fp2)
			self.assertNotEqual(fp1, fp2)
			(backend / 'conversation_summaries.db').unlink()
			self.assertIsNone(dfh_native_stat_fingerprint(ag_native))
			cx_home = base / 'codex_home'
			cx_home.mkdir()
			cx_log = cx_home / 'rollout.jsonl'
			cx_log.write_text('{}\n', encoding='utf-8')
			cx_native = {'platform': 'codex', 'primary': True, 'conversation_id': CID, 'native_backend': str(cx_home), 'source_file': str(cx_log), 'active_turn_id': 't1', 'has_subagent_threads': False, 'turns': [{'turn_id': 't1', 'delegation': {'subagent_step_count': 0}}]}
			self.assertIsNone(dfh_native_stat_fingerprint(cx_native))
			(cx_home / 'state_1.sqlite').write_bytes(b's1')
			self.assertIsNotNone(dfh_native_stat_fingerprint(cx_native))
			self.assertIsNone(dfh_native_stat_fingerprint({**cx_native, 'has_subagent_threads': True}))
			cx_no_flag = {k: v for k, v in cx_native.items() if 'has_subagent_threads' != k}
			self.assertIsNone(dfh_native_stat_fingerprint(cx_no_flag))
	# @used-by :mod:`unittest`
	def test_native_stat_fingerprint_honors_ops_settings_for_antigravity_and_codex(self) -> None:
		from Df.Harness.lib.completion_core import dfh_native_stat_fingerprint
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ag_backend = base / 'ag_custom_backend'
			ag_custom_db = base / 'custom_ag/summaries.db'
			ag_custom_convs = base / 'custom_ag/convs'
			ag_custom_convs.mkdir(parents=True)
			ag_backend.mkdir(parents=True)
			ag_log = base / 'custom_ag/transcript_full.jsonl'
			ag_log.write_text('{}\n', encoding='utf-8')
			ag_custom_db.write_bytes(b'sum1')
			(ag_custom_convs / f'{CID}.db').write_bytes(b'conv1')
			ag_cfg = {'platforms': {'antigravity': {'adapter': 'antigravity', 'instances': {'custom_ag': {'enabled': True, 'system_paths': {'backend_dir': str(ag_backend), 'conversations_db': str(ag_custom_db), 'conversations_dir': str(ag_custom_convs)}}}}}}
			ag_native = {'platform': 'antigravity', 'primary': True, 'instance': 'custom_ag', 'conversation_id': CID, 'native_backend': str(ag_backend), 'source_file': str(ag_log), 'active_turn_id': f'ag-{CID}-0', 'turns': [{'turn_id': f'ag-{CID}-0', 'delegation': {'subagent_step_count': 0}}]}
			self.assertIsNone(dfh_native_stat_fingerprint(ag_native))
			ag_fp1 = dfh_native_stat_fingerprint(ag_native, ops={'settings': lambda: ag_cfg})
			self.assertIsNotNone(ag_fp1)
			ag_custom_db.write_bytes(b'sum1-mutated')
			self.assertNotEqual(ag_fp1, dfh_native_stat_fingerprint(ag_native, ops={'settings': lambda: ag_cfg}))
			cx_home = base / 'cx_custom_home'
			cx_home.mkdir()
			cx_log = cx_home / 'rollout.jsonl'
			cx_log.write_text('{}\n', encoding='utf-8')
			cx_db = cx_home / 'custom_state_1.sqlite'
			cx_db.write_bytes(b'cx1')
			cx_cfg = {'platforms': {'codex': {'adapter': 'codex', 'instances': {'custom_cx': {'enabled': True, 'home': str(cx_home), 'system_paths': {'state_db_glob': (cx_home / 'custom_state_*.sqlite').as_posix()}}}}}}
			cx_native = {'platform': 'codex', 'primary': True, 'instance': 'custom_cx', 'conversation_id': CID, 'native_backend': str(cx_home), 'source_file': str(cx_log), 'active_turn_id': 't1', 'has_subagent_threads': False, 'turns': [{'turn_id': 't1', 'delegation': {'subagent_step_count': 0}}]}
			self.assertIsNone(dfh_native_stat_fingerprint(cx_native))
			cx_fp1 = dfh_native_stat_fingerprint(cx_native, ops={'settings': lambda: cx_cfg})
			self.assertIsNotNone(cx_fp1)
			cx_db.write_bytes(b'cx1-mutated')
			self.assertNotEqual(cx_fp1, dfh_native_stat_fingerprint(cx_native, ops={'settings': lambda: cx_cfg}))
	# @used-by :mod:`unittest`
	def test_pre_invocation_fast_exit_fails_closed_on_missing_corrupt_or_empty_conv_db(self) -> None:
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			proj, backend, log_file = _seed_ag_turn(Path(td).resolve())
			payload = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			check_pre_invocation.evaluate_pre_invocation_payload(payload, backend_override=backend)
			self.assertEqual({}, check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			conv_db = backend / 'conversations' / f'{CID}.db'
			conv_db.unlink()
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			conv_db.write_bytes(b'not-a-valid-sqlite-database')
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			conv_db.unlink()
			with closing(sqlite3.connect(conv_db)) as conn:
				conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
				conn.commit()
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
	# @used-by :mod:`unittest`
	def test_pre_invocation_fast_exit_respects_canonical_overlays_and_dual_repo_layouts(self) -> None:
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			proj, backend, log_file = _seed_ag_turn(Path(td).resolve())
			payload = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			check_pre_invocation.evaluate_pre_invocation_payload(payload, backend_override=backend)
			ov_p = proj / '\ua616/paths.json'
			ov_p.write_text(json.dumps({'version': 1, 'profile': 'v2_software', 'paths': {'incoming_dir': '${DATA_DIR}/incoming'}}), encoding='utf-8')
			self.assertEqual({}, check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			for bad_ov in (
				{'version': 1, 'paths': {'agent_dir': '${PROJECT_ROOT}/alt'}},
				{'version': 1, 'variables': {'AGENT_DIR_NAME': 'alt_agent'}},
				{'version': 1, 'profile': 'dual_repo'},
				{'version': 1, 'extends': 'dual_repo'},
			):
				ov_p.write_text(json.dumps(bad_ov), encoding='utf-8')
				self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend), bad_ov)
			ov_p.write_text(json.dumps({'version': 1, 'profile': 'v2_software'}), encoding='utf-8')
			(proj / '.agents').mkdir(exist_ok=True)
			(proj / '.agents/paths.json').write_text(json.dumps({'version': 1, 'profile': 'v2_software'}), encoding='utf-8')
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			(proj / '.agents/paths.json').unlink()
			ov_p.unlink()
			(proj / '_/\ua616').mkdir(parents=True, exist_ok=True)
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			(proj / '_/\ua616').rmdir()
			(proj / '_/\ua66e').mkdir(parents=True, exist_ok=True)
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			(proj / '_/\ua66e').rmdir()
			(proj / 'code').mkdir(exist_ok=True)
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			(proj / 'code').rmdir()
			(proj / '_').rmdir()
			with patch.dict('os.environ', {'HARNESS_PATHS_FILE': str(proj / 'custom_paths.json')}):
				self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
			with patch.object(check_pre_invocation, '_fast_is_link', side_effect=lambda p: 'data' == p.name):
				self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
	# @used-by :mod:`unittest`
	def test_pre_invocation_fast_exit_skips_heavy_imports_and_preserves_handoff(self) -> None:
		import check_pre_invocation
		with tempfile.TemporaryDirectory() as td:
			proj, backend, log_file = _seed_ag_turn(Path(td).resolve())
			payload = {'conversationId': CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			first = check_pre_invocation.evaluate_pre_invocation_payload(payload, backend_override=backend)
			self.assertIn('injectSteps', first)
			code = (
				'import json, sys\n'
				'from pathlib import Path\n'
				'sys.path.insert(0, sys.argv[1])\n'
				'import check_pre_invocation\n'
				'out_cov = check_pre_invocation.evaluate_pre_invocation_payload(json.loads(sys.argv[2]), backend_override=Path(sys.argv[3]))\n'
				'out_ch = check_pre_invocation.evaluate_pre_invocation_payload(json.loads(sys.argv[4]), backend_override=Path(sys.argv[3]))\n'
				'heavy = [m for m in ("agent_tools.completion", "agent_tools.runtime", "Df.Harness.Hook.PreInvocationGate") if m in sys.modules]\n'
				'print(json.dumps({"cov": out_cov, "ch": out_ch, "heavy": heavy}))\n'
			)
			child_pay = {'conversationId': CHILD_CID, 'cwd': str(proj), 'transcriptPath': str(log_file)}
			out = _run_probe(code, json.dumps(payload), str(backend), json.dumps(child_pay))
			self.assertEqual({}, out['cov'])
			self.assertEqual({}, out['ch'])
			self.assertEqual([], out['heavy'])
			handoff_p = proj / '\ua616/data/turns/handoff00000000000000000000000000000000.json'
			handoff_p.write_text(json.dumps({'key': 'handoff00000000000000000000000000000000', 'conversation_id': CID, 'status': 'handed_off', 'native_start_step': 0, 'handed_off_to': {'project_root': str(proj)}}), encoding='utf-8')
			self.assertIsNone(check_pre_invocation._try_fast_exit(payload, backend_override=backend))
	# @used-by :mod:`unittest`
	def test_prepare_once_reuses_begin_native_scan_and_invalidates_on_mutation(self) -> None:
		from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
		from agent_tools import completion
		with tempfile.TemporaryDirectory() as td:
			proj, backend, log_file = _seed_ag_turn(Path(td).resolve())
			calls: list[int] = []
			orig_scan = TurnScanner.scan
			# @used-by :meth:`LazyStartupAndNativeReuseTests.test_prepare_once_reuses_begin_native_scan_and_invalidates_on_mutation()`
			def _counted_scan(self_obj):
				calls.append(1)
				return orig_scan(self_obj)
			with patch.object(TurnScanner, 'scan', _counted_scan):
				res = completion.prepare(proj, '4879 x 3589 = 17510731.\n', CID, platform='antigravity', backend=backend)
			self.assertTrue(res['ready'])
			self.assertEqual(1, len(calls))
			calls.clear()
			orig_locked = completion.locked
			# @used-by :meth:`LazyStartupAndNativeReuseTests.test_prepare_once_reuses_begin_native_scan_and_invalidates_on_mutation()`
			@contextmanager
			def _mutating_locked(lock_path, *a, **kw):
				with orig_locked(lock_path, *a, **kw):
					if 'turn-' in Path(lock_path).name:
						log_file.write_text(log_file.read_text(encoding='utf-8') + json.dumps({'step_index': 1, 'type': 'GENERIC', 'content': 'tick'}) + '\n', encoding='utf-8')
					yield
			with patch.object(TurnScanner, 'scan', _counted_scan), patch.object(completion, 'locked', _mutating_locked):
				res2 = completion.prepare(proj, '4879 x 3589 = 17510731.\n', CID, platform='antigravity', backend=backend)
			self.assertTrue(res2['ready'])
			self.assertEqual(2, len(calls))
	# @used-by :mod:`unittest`
	def test_project_paths_lazy_journal_defers_disk_scan_until_accessed(self) -> None:
		from Df.Harness.Path import ProjectPaths as pp_mod
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'lazy_proj'
			(proj / '\ua616/data/turns').mkdir(parents=True)
			(proj / '\ua66e/\u227b/1\u201320').mkdir(parents=True)
			(proj / '\ua66e/\u227a/1\u201320').mkdir(parents=True)
			(proj / '\ua66e/\u227b/1\u201320/1.md').write_text('req\n', encoding='utf-8')
			(proj / '\ua66e/\u227a/1\u201320/1.md').write_text('res\n', encoding='utf-8')
			calls: list[Path] = []
			orig_inspect = pp_mod.dfh_inspect_journal_dir_on_disk
			# @used-by :meth:`LazyStartupAndNativeReuseTests.test_project_paths_lazy_journal_defers_disk_scan_until_accessed()`
			def _counted_inspect(jdir, reg):
				calls.append(jdir)
				return orig_inspect(jdir, reg)
			with patch.object(pp_mod, 'dfh_inspect_journal_dir_on_disk', side_effect=_counted_inspect):
				pp = pp_mod.ProjectPaths(proj, _register_links=False)
				_ = (pp.linked_roots, pp.code_repos, pp.turns_dir, pp.scratch_dir, pp.data_dir)
				self.assertEqual(0, len(calls))
				self.assertEqual(3, pp.journal_version)
				first_cnt = len(calls)
				self.assertGreater(first_cnt, 0)
				self.assertEqual(3, pp.journal_version)
				self.assertEqual(first_cnt, len(calls))
				self.assertEqual((proj / '\ua66e/\u227b').resolve(), pp.path('journal_req_dir'))
				self.assertEqual((proj / '\ua66e/\u227a').resolve(), pp.path('journal_res_dir'))
				self.assertEqual(3, pp.to_dict(check_exists=False)['journal_version'])
	# @used-by :mod:`unittest`
	def test_upwork_project_run_honors_mock_patched_extract_upwork_job(self) -> None:
		import argparse
		from Df.Harness.Upwork.CliRunner import CliRunner
		from agent_tools import upwork_project
		seen: list[str] = []
		# @used-by :meth:`LazyStartupAndNativeReuseTests.test_upwork_project_run_honors_mock_patched_extract_upwork_job()`
		def _fake_extract(url: str, **kw):
			seen.append(url)
			return {'url': url}
		with patch.object(upwork_project, 'extract_upwork_job', _fake_extract), patch.object(CliRunner, 'run', lambda self_obj: self_obj._CliRunner__extract_fn('https://example.test/job')):
			out = upwork_project.run(argparse.Namespace(command='inspect'))
		self.assertEqual({'url': 'https://example.test/job'}, out)
		self.assertEqual(['https://example.test/job'], seen)
if '__main__' == __name__:
	unittest.main()