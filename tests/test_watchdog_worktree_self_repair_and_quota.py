# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import os
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
for _p in (WT_ROOT / 'scripts', WT_ROOT / 'tests'):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
class WatchdogWorktreeSelfRepairAndQuotaTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_manifest_and_watchdog_defaults_raised_to_30s_and_25s(self) -> None:
		from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
		from Df.Harness.lib.runtime_launcher_templates import dfh_compile_runner_common
		canon = GlobalCustomizationManager.canonical_global_hooks(WT_ROOT)
		manifest = json.loads((WT_ROOT / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
		self.assertEqual(canon, manifest)
		self.assertEqual(30, canon['rules-and-server-gate']['PreToolUse'][0]['hooks'][0]['timeout'])
		self.assertEqual(30, canon['final-turn-gate']['PreInvocation'][0]['timeout'])
		self.assertEqual(30, canon['final-turn-gate']['Stop'][0]['timeout'])
		pre_lazy = GlobalCustomizationManager.pre_lazy_global_hooks(WT_ROOT)
		self.assertEqual(10, pre_lazy['rules-and-server-gate']['PreToolUse'][0]['hooks'][0]['timeout'])
		self.assertEqual(15, pre_lazy['final-turn-gate']['Stop'][0]['timeout'])
		ns = dfh_compile_runner_common()
		with patch.dict(os.environ, {}, clear=False):
			os.environ.pop('HARNESS_HOOK_WATCHDOG_SECONDS', None)
			for ep in ('check_markdown_slop.py', 'check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_stop_gate.py', 'unknown.py'):
				self.assertEqual(25.0, ns['_watchdog_seconds'](ep))
	# @used-by :mod:`unittest`
	def test_02_worktree_self_repair_allowlist_and_attack_matrix(self) -> None:
		from Df.Harness.Perf.CommandIncidentClassifier import CommandIncidentClassifier
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.lib.runtime_launcher_templates import dfh_compile_runner_common
		self.assertIn('timeout_self_repair_allow', HookTimingLogRepository.DIAGNOSTIC_DECISIONS)
		self.assertIn('timeout_self_repair_allow', CommandIncidentClassifier.TIMEOUT_DECISIONS)
		route = dfh_compile_runner_common()['_watchdog_timeout_response']
		wt = 'C:/work/proj/\ua616/data/worktrees/fix-879'
		allows = (
			{'args': {'Content': 'x = 1\n', 'Path': f'{wt}/scripts/app.py'}, 'name': 'write_file'},
			{'args': {'Path': f'{wt}/tests/test_a.py', 'Replacement': '2', 'Target': '1'}, 'name': 'edit_file'},
			*[{'args': {'CommandLine': c}, 'name': 'run_command'} for c in (f'git -C "{wt}" status', f'git -C "{wt}" diff --stat', f'git -C "{wt}" add -A', f'git -C "{wt}" commit -m "https://github.com/dmitry-ai/harness/issues/879"', f'git -C "{wt}" apply --recount "C:/work/proj/\ua616/data/scratch/p.patch"', f'python -m pytest -q -x -k test_ok "{wt}/tests/test_a.py"', f'python "C:/work/harness.py" xref-sync "{wt}"', f'python "C:/work/harness.py" xref-check "{wt}"', f'python "C:/work/harness.py" arch-prepare "C:/work/proj" --repo "{wt}" --spec-file "C:/work/proj/\ua616/data/scratch/s.md"')],
		)
		for tc in allows:
			out_s, rc, dec_ov = route('check_rules_and_server_gate.py', json.dumps({'toolCall': tc}))
			self.assertEqual((0, 'allow', 'timeout_self_repair_allow'), (rc, json.loads(out_s)['decision'], dec_ov), tc)
		denies = (
			*[{'args': {'Content': 'x', 'Path': p}, 'name': 'write_file'} for p in ('C:/work/proj/\u2c0f/\u227b/\u2655/\u26ef/scripts/app.py', f'{wt}/../../turns/state.json', 'C:/work/proj/\ua616/data/turns/abc.json', wt)],
			*[{'args': {'CommandLine': c}, 'name': 'run_command'} for c in (f'git -C "{wt}" push', f'git -C "{wt}" commit --no-verify -m x', f'git -C "{wt}" commit -nm x', f'git -C "{wt}" commit -an -m x', f'git -C "{wt}" diff --output=C:/work/main/x', f'git -C "{wt}" apply --unsafe-paths p.patch', f'git -C "{wt}" apply --directory=../../main p.patch', f'git -C "{wt}" status && rm -rf /', f'git -C "{wt}" status ; echo pwn', f'git -C "{wt}" status | cat', f'python -c "import os" "{wt}/scripts/a.py"', f'pytest -oaddopts=--rootdir=C:/main "{wt}/tests/test_a.py"', f'pytest -c=C:/main/p.ini "{wt}/tests/test_a.py"', f'pytest -p evil "{wt}/tests/test_a.py"', f'python "C:/work/harness.py" xref-sync "C:/work/main" --file "{wt}/x.py"', f'python "C:/work/harness.py" arch-prepare "C:/work/main" --repo "C:/work/main" --spec-file "{wt}/s.md"', f'python "C:/work/harness.py" worktree-land "{wt}"', 'git -C "C:/work/proj" status')],
		)
		for tc in denies:
			out_s, rc, dec_ov = route('check_rules_and_server_gate.py', json.dumps({'toolCall': tc}))
			self.assertEqual((0, 'deny', 'timeout_deny'), (rc, json.loads(out_s)['decision'], dec_ov), tc)
	# @used-by :mod:`unittest`
	def test_03_pre_tool_registry_tracks_elapsed_ms_and_culprit_gate(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			empty, gdir = (base / 'empty', base / 'extra_gates')
			empty.mkdir()
			gdir.mkdir()
			(gdir / 'slow_synth.py').write_text("import time\nNAME = 'SLOW-SYNTH-GATE'\nPRIORITY = 5\nTOOLS = frozenset({'read_file'})\ndef check(name, args, payload):\n\ttime.sleep(0.06)\n\treturn None\n", encoding='utf-8')
			reg = PreToolRegistry(pkg_name='nonexistent_pkg', pkg_dir=empty)
			with patch.object(PreToolRegistry, 'SLOW_GATE_SLA_MS', 30.0):
				dec = reg.run('read_file', {'Path': 'x.txt'}, {}, extra_dirs=[gdir], record_stall=False)
			self.assertEqual({'decision': 'allow'}, dec)
			metrics = PreToolRegistry.last_run_metrics()
			self.assertEqual('SLOW-SYNTH-GATE', metrics['culprit_gate'])
			self.assertGreaterEqual(metrics['culprit_elapsed_ms'], 30.0)
			self.assertIn('SLOW-SYNTH-GATE', metrics['gate_timings_ms'])
	# @used-by :mod:`unittest`
	def test_04_subagent_concurrency_harness_self_repair_quota_carveout(self) -> None:
		from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.Receipt.AtomicJsonlAppender import AtomicJsonlAppender
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		mk_q = lambda f5, fw: {'buckets': [{'remainingFraction': f5, 'window': '5h'}, {'remainingFraction': fw, 'resetTime': '2023-11-20T00:00:00Z', 'window': 'weekly'}]}
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, store = (base / 'proj', base / 'store')
			turns_dir = proj / '\ua616/data/turns'
			turns_dir.mkdir(parents=True)
			cid, clock = ('aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee', [1_700_000_000.0])
			turn_f = turns_dir / 'active-turn.json'
			turn_f.write_text(json.dumps({'conversation_id': cid, 'created_at': '2026-12-24T07:55:00Z', 'status': 'open'}), encoding='utf-8')
			HookTimingLogRepository(store).append_record({'ts': '2026-12-24T08:00:00.000Z', 'script': 'check_rules_and_server_gate.py', 'event': 'PreToolUse', 'conversation_id': cid, 'elapsed_ms': 25000.0, 'decision': 'timeout_deny', 'snapshot_sha': 's1'})
			app = AtomicJsonlAppender(turns_dir / ExecutionReceiptRepository.RECEIPT_FILENAME)
			app.append_line({'action': 'create', 'conversation_id': cid, 'kind': 'issue_action', 'number': 879, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-24T07:59:00Z'})
			payload, one_w = ({'conversationId': cid, 'cwd': str(proj)}, {'Prompt': 'repair', 'Role': 'Repair Worker', 'TypeName': 'self'})
			two_w = {'Subagents': [one_w, one_w]}
			mk_g = lambda q: SubagentConcurrencyPreToolGate(now_fn=lambda: clock[0], quota_fn=lambda: q, running_fn=lambda p, c: 0)
			with patch.dict(os.environ, {'HARNESS_RUNTIME_STORE': str(store)}):
				with patch.object(HookTimingLogRepository, 'query', side_effect=AssertionError('must not scan timings on healthy quota')):
					self.assertIsNone(mk_g(mk_q(0.80, 0.90)).check('invoke_subagent', two_w, payload))
				clock[0] += 100.0
				gate_ok = mk_g(mk_q(0.15, 0.08))
				self.assertIsNone(gate_ok.check('invoke_subagent', one_w, payload))
				self.assertIn('max_concurrent_workers=1', str(gate_ok.check('invoke_subagent', two_w, payload)))
				for f5, fw in ((0.05, 0.08), (0.15, 0.03)):
					clock[0] += 100.0
					self.assertIsNotNone(mk_g(mk_q(f5, fw)).check('invoke_subagent', one_w, payload))
				clock[0] += 100.0
				turn_f.write_text(json.dumps({'conversation_id': cid, 'created_at': '2026-12-24T08:05:00Z', 'status': 'open'}), encoding='utf-8')
				self.assertIsNotNone(gate_ok.check('invoke_subagent', one_w, payload))
				clock[0] += 100.0
				turn_f.write_text(json.dumps({'conversation_id': cid, 'created_at': '2026-12-24T07:55:00Z', 'status': 'open'}), encoding='utf-8')
				app.append_line({'action': 'fetch', 'conversation_id': cid, 'kind': 'issue_action', 'number': 879, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'ts': '2026-12-24T08:01:00Z'})
				self.assertIsNotNone(gate_ok.check('invoke_subagent', one_w, payload))
	# @used-by :mod:`unittest`
	def test_05_stateless_install_upgrades_legacy_lazy_10s_hooks_to_30s_without_conflict(self) -> None:
		from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
		from agent_tools import native_profiles as native
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			primary = root / 'primary'
			for rel in ('rules', 'skills', 'agents'):
				(primary / rel).mkdir(parents=True, exist_ok=True)
			(primary / 'rules/00-scope.md').write_text('# Scope\n', encoding='utf-8')
			(primary / 'runtime.json').write_text(json.dumps({'version': 2, 'workspace_root': str(root), 'platforms': {'antigravity': {'enabled': True, 'instances': {'A6': {'enabled': True, 'home': str((root / 'A6').resolve())}}}}}), encoding='utf-8')
			cfg = root / 'A6/.gemini/config'
			cfg.mkdir(parents=True, exist_ok=True)
			(cfg / 'hooks.json').write_text(json.dumps(GlobalCustomizationManager.legacy_timeout_global_hooks(primary)), encoding='utf-8')
			res = native.install_native_profiles(('A6',), primary=primary, config_dirs={'A6': cfg}, codex_homes={})
			self.assertTrue(res['valid'], res)
			self.assertEqual([], res['issues'])
			self.assertEqual(30, json.loads((cfg / 'hooks.json').read_text(encoding='utf-8'))['rules-and-server-gate']['PreToolUse'][0]['hooks'][0]['timeout'])
if '__main__' == __name__:
	unittest.main()
