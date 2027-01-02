# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2027-01-02
# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
# https://github.com/dmitry-ai/harness/issues/1713
from Df.Harness.Arch.AuditReportReceiptLedger import AuditReportReceiptLedger
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
# 2027-01-02
# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
# https://github.com/dmitry-ai/harness/issues/1712
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
# 2027-01-02
# "Route StagedGateReceiptCache to V3 local verify-receipts contour (Slice S2)":
# https://github.com/dmitry-ai/harness/issues/1668
from Df.Harness.Git.StagedGateReceiptCache import StagedGateReceiptCache
# 2027-01-02
# "Route CallGraphCache to V3 local xref contour without depth truncation (Slice S2)":
# https://github.com/dmitry-ai/harness/issues/1667
from Df.Harness.Xref.Python.CallGraphCache import CallGraphCache
# 2027-01-02
# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
# https://github.com/dmitry-ai/harness/issues/1666
from Df.Harness.lib import storage as dfh_storage
from Df.Harness.lib.templates import watchdog_analytical, watchdog_routing
from unittest import mock
import json
import tempfile
import unittest
# 2027-01-02
# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
# https://github.com/dmitry-ai/harness/issues/1665
class T255(unittest.TestCase):
	# 2027-01-02
	# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p1'
			tdir = root / 'ꘖ/Ⰿ/♕/turns'
			tdir.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			cid = '11111111-1111-1111-1111-111111111111'
			expected = root / 'ꘖ/♺/active-turns' / f'{cid}.json'
			self.assertEqual(expected, ActiveTurnPointer.pointer_path(tdir, cid))
			written = ActiveTurnPointer.write(tdir, cid, {'role': 'primary', 'turn_key': 'tk1'})
			self.assertEqual(expected, written)
			self.assertEqual(b'*\n', (root / 'ꘖ/♺/.gitignore').read_bytes())
			self.assertFalse((tdir / f'{cid}-active-context.json').exists())
			self.assertEqual('tk1', (ActiveTurnPointer.read(tdir, cid) or {}).get('turn_key'))
			self.assertTrue(ActiveTurnPointer.clear_if_turn_key(tdir, cid, 'tk1'))
			self.assertFalse(expected.exists())
			leg = tdir / f'{cid}-active-context.json'
			leg.write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk2'}), encoding='utf-8')
			self.assertEqual('tk2', (ActiveTurnPointer.read(tdir, cid) or {}).get('turn_key'))
	# 2027-01-02
	# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p2'
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"paths":{"turns_dir":"custom"}}\n', encoding='utf-8')
			self.assertEqual((root, root / 'ꘖ/data/turns'), HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3}\n', encoding='utf-8')
			wt = root / 'ꘖ/♺/worktrees/task-1/sub'
			wt.mkdir(parents=True)
			self.assertEqual(root, HookWorkspaceLocator.unwrap_project_root(wt))
			self.assertEqual((root, root / 'ꘖ/Ⰿ/♕/turns'), HookWorkspaceLocator.fast_turns_dir(wt))
			# 2027-01-02
			# "Add V3 profile names to HookWorkspaceLocator safe default profiles":
			# https://github.com/dmitry-ai/harness/issues/1707
			for prof in ('v3', 'v3_software', 'v3_upwork'):
				(root / 'ꘖ/Ⰿ/♕/paths.json').write_text(json.dumps({'fs_version': 3, 'profile': prof, 'version': 1}), encoding='utf-8')
				self.assertEqual((root, root / 'ꘖ/Ⰿ/♕/turns'), HookWorkspaceLocator.fast_turns_dir(root))
	# 2027-01-02
	# "Route ActiveTurnPointer and HookWorkspaceLocator to V3 contours (Slice S2a)":
	# https://github.com/dmitry-ai/harness/issues/1665
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p3'
			tdir, sent, cid = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꘖ/Ⰿ/♕/.v3-layout.json', '22222222-2222-2222-2222-222222222222')
			tdir.mkdir(parents=True)
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			sent.mkdir()
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			self.assertEqual(tdir / f'{cid}-active-context.json', ActiveTurnPointer.pointer_path(tdir, cid))
			sent.rmdir()
			sent.write_text('{"version":3}\n', encoding='utf-8')
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"paths":{"tracked_dir":"x"}}\n', encoding='utf-8')
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"version":1,"fs_version":3,"variables":{"ARTIFACTS_DIR_NAME":"x"}}\n', encoding='utf-8')
			self.assertIsNone(HookWorkspaceLocator.fast_turns_dir(root))
			(root / 'ꘖ/♺').mkdir(parents=True)
			(root / 'ꘖ/♺/.gitignore').write_bytes(b'*\r\n!keep\n')
			ActiveTurnPointer.write(tdir, cid, {'role': 'primary', 'turn_key': 'tk3'})
			self.assertEqual(b'*\n', (root / 'ꘖ/♺/.gitignore').read_bytes())
	# 2027-01-02
	# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1666
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p4'
			tdir, ptr_dir, sent, cid = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꘖ/♺/active-turns', root / 'ꘖ/Ⰿ/♕/.v3-layout.json', '44444444-4444-4444-4444-444444444444')
			for d in (tdir, ptr_dir, root / 'ꘖ/data/turns', sent):
				d.mkdir(parents=True)
			self.assertIsNone(watchdog_analytical._wd_turns_under(root, True))
			sent.rmdir()
			sent.write_text('{"version":3}\n', encoding='utf-8')
			(ptr_dir / f'{cid}.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk4', 'turns_dir': str(tdir)}), encoding='utf-8')
			(tdir / f'{cid}-emergency.json').write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
			self.assertEqual((tdir, [root]), (watchdog_analytical._wd_turns_under(root, True), watchdog_analytical._wd_turns_owners(tdir)))
			self.assertEqual((True, [root, root]), watchdog_analytical._is_analytical_turn_active({'conversationId': cid, 'cwd': str(root)}))
			self.assertTrue(watchdog_analytical._is_analytical_write_safe({}, str(root / 'ꘖ/♺/scratch/a.md'), {'cwd': str(root)}, [root]))
			self.assertFalse(watchdog_analytical._is_analytical_safe_cmd('cat ꘖ/Ⰿ/♕/turns/a.json'))
			watchdog_analytical._wd_record_emergency_fast_path(tdir, cid)
			exp_lk = dfh_storage._resolve_lock_path(tdir / f'{cid}-emergency.lock')
			self.assertIn('PRETOOL-MUTATION-BYPASS', json.loads((tdir / f'{cid}-emergency.json').read_text(encoding='utf-8'))['bypassed_gates'])
			self.assertEqual(([], True, b'*\n'), (list(tdir.glob('*.lock')) + list(tdir.glob('*.tmp')), exp_lk.is_file(), (root / 'ꘖ/♺/.gitignore').read_bytes()))
	# 2027-01-02
	# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1666
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		wt = 'C:/p/ꘖ/♺/worktrees/w1'
		mk = lambda name, args: watchdog_routing._watchdog_timeout_response('check_rules_and_server_gate.py', json.dumps({'toolCall': {'args': args, 'name': name}}))[2]
		self.assertEqual('timeout_self_repair_allow', mk('run_command', {'CommandLine': f'git -C {wt} status'}))
		self.assertEqual('timeout_self_repair_allow', mk('write_file', {'Path': f'{wt}/scripts/a.py'}))
		self.assertEqual('timeout_recovery_allow', mk('write_file', {'Path': 'C:/p/ꘖ/♺/scratch/ans.md'}))
		self.assertEqual('timeout_recovery_allow', mk('write_file', {'Path': 'C:/p/ꘖ/Ⰿ/♕/continuation.md'}))
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p5'
			(root / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
			(root / 'ꘖ/♺/active-turns').mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			cid = '55555555-5555-5555-5555-555555555555'
			(root / 'ꘖ/♺/active-turns' / f'{cid}.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary'}), encoding='utf-8')
			self.assertTrue(watchdog_routing._is_primary_emergency_caller({'conversationId': cid, 'cwd': str(root)}))
	# 2027-01-02
	# "Route standalone watchdog templates to V3 three-contour paths (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1666
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p6'
			tdir, ptr_dir, cid = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꘖ/♺/active-turns', '66666666-6666-6666-6666-666666666666')
			tdir.mkdir(parents=True)
			ptr_dir.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(tdir / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary'}), encoding='utf-8')
			(ptr_dir / f'{cid}.json').write_text('{bad json', encoding='utf-8')
			self.assertIsNone(watchdog_analytical._wd_read_ptr(tdir, cid))
			(tdir / f'{cid}-emergency.json').write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
			with mock.patch.object(watchdog_analytical, '_wd_is_link', side_effect=lambda p: p == root / 'ꘖ/♺'):
				watchdog_analytical._wd_record_emergency_fast_path(tdir, cid)
			self.assertEqual([], list(tdir.glob('*.lock')) + list(tdir.glob('*.tmp')))
			self.assertEqual([], json.loads((tdir / f'{cid}-emergency.json').read_text(encoding='utf-8'))['bypassed_gates'])
	# 2027-01-02
	# "Route CallGraphCache to V3 local xref contour without depth truncation (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1667
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3_root = Path(tmp).resolve() / 'v3'
			deep_v3 = v3_root / 'a/b/c/d/e/f/g'
			deep_v3.mkdir(parents=True)
			(v3_root / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3_root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertEqual(v3_root / 'ꘖ/Ⰿ/♙/xref/xref-py-graph.sqlite', CallGraphCache.cache_path(deep_v3))
			leg_root = Path(tmp).resolve() / 'leg'
			deep_leg = leg_root / 'a/b/c/d/e/f/g'
			deep_leg.mkdir(parents=True)
			(leg_root / 'ꘖ/data').mkdir(parents=True)
			self.assertEqual(leg_root / 'ꘖ/data/caches/xref-py-graph.sqlite', CallGraphCache.cache_path(deep_leg))
	# 2027-01-02
	# "Route StagedGateReceiptCache to V3 local verify-receipts contour (Slice S2)":
	# https://github.com/dmitry-ai/harness/issues/1668
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3_root = Path(tmp).resolve() / 'v3'
			deep_v3 = v3_root / 'a/b/c/d/e/f/g'
			deep_v3.mkdir(parents=True)
			(v3_root / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3_root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			self.assertEqual(v3_root / 'ꘖ/Ⰿ/♙/verify-receipts/staged-gate-receipts.json', StagedGateReceiptCache.cache_path(deep_v3))
			StagedGateReceiptCache.record_pass(deep_v3, 'fp-v3-1')
			self.assertTrue(StagedGateReceiptCache.has_valid_receipt(deep_v3, 'fp-v3-1'))
			self.assertEqual(b'*\n', (v3_root / 'ꘖ/Ⰿ/♙/.gitignore').read_bytes())
			leg_root = Path(tmp).resolve() / 'leg'
			deep_leg = leg_root / 'a/b/c/d/e/f/g'
			deep_leg.mkdir(parents=True)
			(leg_root / 'ꘖ/data').mkdir(parents=True)
			self.assertEqual(leg_root / 'ꘖ/data/caches/staged-gate-receipts.json', StagedGateReceiptCache.cache_path(deep_leg))
	# 2027-01-02
	# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
	# https://github.com/dmitry-ai/harness/issues/1712
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			ev = v3 / 'ꘖ/Ⰿ/♕/KB/Evidence/GitHub/acme__repo'
			ev.mkdir(parents=True)
			with mock.patch('agent_tools.path_registry.project_paths', side_effect=ValueError('fallback')):
				self.assertEqual([ev.resolve()], IssueCloseVerifier._IssueCloseVerifier__evidence_dirs_for_root(v3, 'acme__repo'))
	# 2027-01-02
	# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
	# https://github.com/dmitry-ai/harness/issues/1713
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		self.assertEqual((None, 'scripts/a.py'), AuditReportReceiptLedger._AuditReportReceiptLedger__strip_known_roots('ꘖ/♺/worktrees/w1/scripts/a.py', None, ()))
