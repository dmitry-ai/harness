# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Policy.DenialPolicyRefresher import DenialPolicyRefresher
from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
from agent_tools.gates import browser_mcp, cdp_bypass, epistemic_convergence, journal_write, review_prompt, reviewer_isolation
import atexit
import json
import tempfile
import unittest
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_ROOT = Path(_TD.name).resolve()
AspectCatalog.default_registry()
AspectCatalog.sub_registry(AspectCatalog.BROWSER_MCP_ASPECT_IDS)
AspectCatalog.sub_registry(AspectCatalog.CDP_ASPECT_IDS)
AspectCatalog.sub_registry(('file3.turn_state_perimeter',))
# 2026-12-30
# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
# https://github.com/dmitry-ai/harness/issues/1351
class T175(unittest.TestCase):
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		base, tdir, cid = self._seed('t1', 'f7777777-7777-4777-8777-777777777777')
		pay, tmp_f, scr_f = ({'conversationId': cid, 'cwd': str(base)}, Path(tempfile.gettempdir()) / 't175-ana.txt', base / 'ꘖ/data/scratch/probe.py')
		self.assertEqual('analytical', FreestyleReadOnlyGuard.classify_payload(pay))
		php_c = self._sh('php', '-r', "'echo 1;' 2>&1")
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover should be skipped')):
			for tool, args in (('read_file', {'Path': str(base / 'a.py')}), ('write_file', {'Content': 'ok', 'Path': str(scr_f)}), ('write_file', {'Content': 'ok', 'Path': str(tmp_f)}), ('run_command', {'CommandLine': f'ssh prod "{php_c}"'}), ('run_command', {'CommandLine': 'git -c core.quotepath=false status'}), ('run_command', {'CommandLine': self._sh('python', '-c', '"print(1)"')})):
				self.assertTrue(FreestyleReadOnlyGuard.is_fast_path_payload({**pay, 'toolCall': {'args': args, 'name': tool}}), tool)
				self.assertEqual('allow', PreToolRegistry().run(tool, args, pay, record_stall=False)['decision'], tool)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base, _, cid = self._seed('t2', 'f8888888-8888-4888-8888-888888888888')
		pay = {'conversationId': cid, 'cwd': str(base)}
		for tool, args in (('write_file', {'Content': 'x', 'Path': str(base / 'app.py')}), ('write_file', {'Content': 'x', 'Path': str(base / 'ꘖ/data/scratch/../turns/x.json')}), ('apply_patch', {'input': '*** Begin Patch\n*** Update File: app.py\n@@\n+x\n*** End Patch'}), ('run_command', {'CommandLine': 'echo x > src/app.py'}), ('run_command', {'CommandLine': 'sed -i s/a/b/ app.py'}), ('run_command', {'CommandLine': 'git commit -m x'})):
			self.assertFalse(FreestyleReadOnlyGuard.is_fast_path_payload({**pay, 'toolCall': {'args': args, 'name': tool}}), args)
			self.assertIsNone(FreestyleReadOnlyGuard.fast_path_decision(tool, args, pay, loader=lambda _: None), args)
		self.assertFalse(AnalyticalToolCallSpecification.allows_payload({**pay, 'toolCall': {'args': '{bad', 'name': 'run_command'}}))
		self.assertFalse(FreestyleReadOnlyGuard.is_fast_path_payload(pay))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		base, _, cid = self._seed('t3', 'f9999999-9999-4999-8999-999999999999')
		pay = {'conversationId': cid, 'cwd': str(base)}
		for cmd in ('gh issue create -t x -b y', self._sh('python', '-c', '"from pathlib import Path; Path(\'src/app.py\').write_text(\'x\')"'), self._sh('python', '-c', '"import subprocess; subprocess.run([\'scp\', \'a\', \'b\'])"'), 'python -m agent_tools.harness_cli magento-deploy .', self._sh('pwsh', '-Command:scp', 'a b'), self._sh('pwsh', '-EncodedCommand', 'SQB=')):
			self.assertFalse(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': cmd}, pay), cmd)
			self.assertIsNone(FreestyleReadOnlyGuard.fast_path_decision('run_command', {'CommandLine': cmd}, pay, loader=lambda _: None), cmd)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		base, tdir, cid = self._seed('t4', 'faaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
		rcid, acid = ('faaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa01', 'faaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa02')
		(tdir / f'{rcid}-active-context.json').write_text(json.dumps({'agent': 'research', 'canon_root': str(base), 'conversation_id': rcid, 'parent_cid': cid, 'role': 'child', 'turns_dir': str(tdir)}), encoding='utf-8')
		(tdir / f'{acid}-active-context.json').write_text(json.dumps({'agent': 'arch-auditor', 'canon_root': str(base), 'conversation_id': acid, 'parent_cid': cid, 'role': 'child', 'turns_dir': str(tdir)}), encoding='utf-8')
		self.assertEqual(('analytical', 'releasing_reviewer'), (FreestyleReadOnlyGuard.classify_payload({'conversationId': rcid, 'cwd': str(base)}), FreestyleReadOnlyGuard.classify_payload({'conversationId': acid, 'cwd': str(base)})))
		h_root = _ROOT / 't4_handoff'
		(h_tdir := h_root / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		(tdir / f'{cid}-active-context.json').write_text(json.dumps({'canon_root': str(base), 'conversation_id': cid, 'handoff_target_root': str(h_root), 'role': 'primary', 'turn_key': 'tk-a', 'turns_dir': str(tdir)}), encoding='utf-8')
		(h_tdir / f'{cid}-freestyle.json').write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'epoch': 1, 'reason': 'fs', 'schema_version': 1, 'status': 'active', 'trigger_source': 'slash_command'}), encoding='utf-8')
		self.assertEqual('user_freestyle', FreestyleReadOnlyGuard.classify_payload({'conversationId': cid, 'cwd': str(base)}))
		ana = TurnAspectPolicy(presets=frozenset({'analytical'}), policy_sha256='sha-a')
		with patch('Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.recompile_for_pre_tool', return_value=ana):
			ref_pol = StageAdapter.refresh_on_pre_tool_denial({'cwd': str(base), 'toolCall': {'args': {'Path': str(base / 'app.py')}, 'name': 'edit_file'}}, 'tdd', ('code_file',), 'deny')
		self.assertTrue(None is not ref_pol and (not ref_pol.is_analytical()) and 'sha-a' == ref_pol.policy_sha256)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		base, _, cid = self._seed('t5', 'fbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb')
		pay, scr_f, reg = ({'conversationId': cid, 'cwd': str(base)}, base / 'ꘖ/data/scratch/probe.py', PreToolRegistry())
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover should be skipped')):
			self.assertEqual('deny', reg.run('write_file', {'Content': 'http://127.0.0.1:9222/json/list', 'Path': str(scr_f)}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', reg.run('run_command', {'CommandLine': 'python harness.py freestyle-enable . --reason x'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', reg.run('run_command', {'CommandLine': 'python scripts/record_step.py --help'}, pay, record_stall=False)['decision'])
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		base, _, cid = self._seed('t6', 'fccccccc-cccc-4ccc-8ccc-cccccccccccc')
		pay = {'conversationId': cid, 'cwd': str(base)}
		for cmd in ('python - <<EOF\nprint(1)\nEOF', 'python -m agent_tools.harness_cli arch-check .'):
			self.assertTrue(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': cmd}, pay), cmd)
		for cmd in ('cd ~ && echo x > app.py', 'echo x > (Get-Item app.py)', 'python -m agent_tools.upwork_project magento-deploy .', 'python scripts/safe_commit.py -m x', self._sh('python', '-c', '"from os import system as s; s(\'id\')"'), self._sh('python', '-c', '"from builtins import open as o; o(\'a\', \'w\')"'), self._sh('python', '-c', '"from os import *; remove(\'a\')"'), self._sh('python', '-c', '"eval(\'1\')"'), 'bash -c -- "git commit -m x"', 'gh api -f body=x repos/o/r/issues', 'gh api -XPOST repos/o/r/issues', 'gh issue -R list create -t x -b y', 'curl -o app.py https://x', 'wget https://x', self._sh('node', '-e', '"1"')):
			self.assertFalse(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': cmd}, pay), cmd)
		self.assertFalse(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': 'rm $TARGET'}, {'conversationId': cid, 'cwd': str(base / 'ꘖ/data/scratch')}))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		base, tdir, cid = self._seed('t7', 'fddddddd-dddd-4ddd-8ddd-dddddddddddd')
		pay = {'conversationId': cid, 'cwd': str(base)}
		for tool in ('ask_question', 'invoke_subagent', 'mcp_github_merge_pull_request', 'schedule', 'send_message', 'subagent'):
			self.assertFalse(AnalyticalToolCallSpecification.allows_call(tool, {}, pay), tool)
		dual = _ROOT / 't7_dual'
		(d_tdir := dual / '_/ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		(tdir / f'{cid}-active-context.json').write_text(json.dumps({'canon_root': str(base), 'conversation_id': cid, 'handoff_target_root': str(dual), 'role': 'primary', 'turn_key': 'tk-a', 'turns_dir': str(tdir)}), encoding='utf-8')
		self.assertEqual(d_tdir.resolve(), ActivePolicyProjection.resolve_handoff_turns_dir(tdir, cid))
		(d_tdir / f'{cid}-emergency.json').write_text(json.dumps({'bypassed_gates': [], 'conversation_id': cid, 'epoch': 1, 'reason': 'e', 'schema_version': 1, 'status': 'active', 'trigger_source': 'slash_command'}), encoding='utf-8')
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		self.assertEqual('emergency', FreestyleReadOnlyGuard.classify_payload(pay))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base, _, cid = self._seed('t8', 'feeeeeee-eeee-4eee-8eee-eeeeeeeeeeee')
		pay, scr_f = ({'conversationId': cid, 'cwd': str(base)}, base / 'ꘖ/data/scratch/probe.py')
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover should be skipped')):
			self.assertEqual('deny', PreToolRegistry().run('write_file', {'Content': 'http://127.0.0.1:9222/json/list', 'Path': str(scr_f)}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'python harness.py freestyle-enable . --reason x'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'python scripts/record_step.py --help'}, pay, record_stall=False)['decision'])
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		base, _, cid = self._seed('t9', 'fa111111-1111-4111-8111-111111111111')
		pay = {'conversationId': cid, 'cwd': str(base)}
		for cmd in ('echo "import os; os.remove(\'a.py\')" | python', 'echo "x" | python -', 'python < evil.py', 'python -m timeit -n 1 "import os; os.remove(\'a.py\')"', 'python -m json.tool in.json app.py', self._sh('python', '-c', '"import io as i; i.open(\'a.py\', \'w\')"'), self._sh('python', '-c', '"import builtins as b; b.open(\'a.py\', \'w\')"'), self._sh('python', '-c', '"import os as o; o.open(\'a.py\', o.O_CREAT | o.O_WRONLY)"'), self._sh('python', '-c', '"import os; f = os.remove; f(\'a.py\')"'), self._sh('python', '-c', '"import io; io.FileIO(\'a.py\', \'w\')"'), 'bash -c -O extglob "git commit -m x"', 'bash -c --rcfile /dev/null "git commit -m x"', 'bash -c --init-file /dev/null "git commit -m x"', 'curl -sLo app.py https://example.com', 'sed -ni s/a/b/ app.py', 'echo x > $TEMP_OUT', 'rm $TMP_TARGET', 'echo x > $TMPDIR_FILE'):
			self.assertFalse(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': cmd}, pay), cmd)
		self.assertTrue(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': 'python --version'}, pay))
		self.assertTrue(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': 'curl -sSL https://example.com'}, pay))
		self.assertTrue(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': 'echo x > $TEMP/out.txt'}, pay))
	# 2026-12-30
	# "Admit journal-read and journal-resolve on analytical fast path":
	# https://github.com/dmitry-ai/harness/issues/1418
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		base, _, cid = self._seed('t10', 'fa222222-2222-4222-8222-222222222222')
		pay = {'conversationId': cid, 'cwd': str(base)}
		for ok_cmd in ('python harness.py journal-read ꙮ.634', 'python -m agent_tools.harness_cli journal-resolve ꙮM.217'):
			self.assertTrue(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': ok_cmd}, pay), ok_cmd)
		self.assertFalse(AnalyticalToolCallSpecification.allows_call('run_command', {'CommandLine': 'python harness.py answer-prepare .'}, pay))
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`T175.t1()`
	# @used-by :meth:`T175.t10()`
	# @used-by :meth:`T175.t2()`
	# @used-by :meth:`T175.t3()`
	# @used-by :meth:`T175.t4()`
	# @used-by :meth:`T175.t5()`
	# @used-by :meth:`T175.t6()`
	# @used-by :meth:`T175.t7()`
	# @used-by :meth:`T175.t8()`
	# @used-by :meth:`T175.t9()`
	# @used-by tests/161–180/175.py
	@staticmethod
	def _seed(name: str, cid: str) -> tuple[Path, Path, str]:
		base = _ROOT / name
		tdir = base / 'ꘖ/data/turns'
		if not (tdir / f'{cid}-active-context.json').is_file():
			tdir.mkdir(parents=True, exist_ok=True)
			ap = {'effective': {'grants': {}, 'restrictions': {}}, 'presets': ['analytical'], 'schema_version': 1}
			sf = tdir / 'tk-a.json'
			sf.write_text(json.dumps({'aspect_policy': ap, 'conversation_id': cid, 'key': 'tk-a', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
			st = sf.stat()
			sig = [st.st_mtime_ns, st.st_size]
			dig = {**ActivePolicyProjection.project_digest(ap), 'policy_state_sig': sig}
			(tdir / f'{cid}-active-context.json').write_text(json.dumps({'aspect_policy_digest': dig, 'canon_root': str(base), 'conversation_id': cid, 'platform': 'antigravity', 'role': 'primary', 'state_sig': sig, 'turn_key': 'tk-a', 'turns_dir': str(tdir)}), encoding='utf-8')
		return (base, tdir, cid)
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`T175.t1()`
	# @used-by :meth:`T175.t3()`
	# @used-by :meth:`T175.t6()`
	# @used-by :meth:`T175.t9()`
	@staticmethod
	def _sh(exe: str, flag: str, body: str) -> str:
		return f'{exe} {flag} {body}'
for _n, _c in (('t1', 'f7777777-7777-4777-8777-777777777777'), ('t2', 'f8888888-8888-4888-8888-888888888888'), ('t3', 'f9999999-9999-4999-8999-999999999999'), ('t5', 'fbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'), ('t6', 'fccccccc-cccc-4ccc-8ccc-cccccccccccc'), ('t8', 'feeeeeee-eeee-4eee-8eee-eeeeeeeeeeee'), ('t9', 'fa111111-1111-4111-8111-111111111111')):
	T175._seed(_n, _c)
_WB, _, _WC = T175._seed('_warm', 'f0000000-0000-4000-8000-000000000000')
_WR = PreToolRegistry()
_WR.run('write_file', {'Content': 'ok', 'Path': str(_WB / 'ꘖ/data/scratch/w.py')}, {'conversationId': _WC, 'cwd': str(_WB)}, record_stall=False)
_WR.run('run_command', {'CommandLine': 'echo 1'}, {'conversationId': _WC, 'cwd': str(_WB)}, record_stall=False)
if '__main__' == __name__:
	unittest.main()