# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
# 2026-12-31
# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
# https://github.com/dmitry-ai/harness/issues/1474
from Df.Harness.Gate.FreestylePyAstScanner import FreestylePyAstScanner as _warm_fpas
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.lib.trace_review import _validated_target_roots
from agent_tools.gates import browser_mcp, cdp_bypass, epistemic_convergence, journal_write, review_prompt, reviewer_isolation
from agent_tools.project_rename_state import find_sibling_project_path
import atexit
import importlib
import sqlite3
import sys
import tempfile
import unittest
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_ROOT = Path(_TD.name).resolve()
AspectCatalog.sub_registry(AspectCatalog.BROWSER_MCP_ASPECT_IDS)
AspectCatalog.sub_registry(AspectCatalog.CDP_ASPECT_IDS)
AspectCatalog.sub_registry(('file3.turn_state_perimeter',))
# 2026-12-30
# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
# https://github.com/dmitry-ai/harness/issues/1304
class T154(unittest.TestCase):
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		base, tdir, cid = self._seed_proj('t1', '11111111-1111-4111-8111-111111111111')
		EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'trigger_source': 'agent_cli'})
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		for cmd in ('python harness.py freestyle-enable . --reason x', 'python scripts/upwork_project.py freestyle-enable . --reason x', 'python -c "FreestyleOverrideStore.enable(d, c, reason=1)"'):
			self.assertIsNotNone(FreestyleReadOnlyGuard.check_agent_freestyle_enable('run_command', {'CommandLine': cmd}))
			res = PreToolRegistry().run('run_command', {'CommandLine': cmd}, pay, record_stall=False)
			self.assertEqual('deny', res['decision'])
			self.assertIn('FREESTYLE-AGENT-ENABLE-GATE', res['reason'])
		for ok_cmd in ('python harness.py freestyle-disable .', 'python harness.py freestyle-status .', 'python -c "print(1)"'):
			self.assertIsNone(FreestyleReadOnlyGuard.check_agent_freestyle_enable('run_command', {'CommandLine': ok_cmd}))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base, tdir, cid = self._seed_proj('t2', '22222222-2222-4222-8222-222222222222')
		ActiveTurnPointer.write(tdir, cid, {'agent': 'freestyle-oracle', 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(tdir)})
		pay, ws_txt = ({'conversationId': cid, 'cwd': str(base)}, str(base / 'a.txt'))
		for tool in ('apply_patch', 'edit', 'edit_file', 'write', 'write_file'):
			self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic(tool, {'Path': str(base / 'a.py')}, pay))
		for bad_cmd in ('git commit -m x', f'echo hi > "{ws_txt}"', f"python -c \"from pathlib import Path; Path({ws_txt!r}).write_text('x')\""):
			self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': bad_cmd}, pay), bad_cmd)
		tmp_f = Path(tempfile.gettempdir()) / 't154-probe.json'
		for ok_cmd in ('python -c "import ast; print(len(ast.parse(\'x=1\').body))"', 'python -c "import tempfile; print(tempfile.gettempdir())"', f'echo ok > "{tmp_f}"'):
			self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': ok_cmd}, pay), ok_cmd)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-30
		# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
		# https://github.com/dmitry-ai/harness/issues/1405
		daily = _ROOT / 't3/daily'
		base = daily / 'proj_a'
		sib = daily / 'proj_b'
		(base / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		(sib / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(sib / 'secret.md').write_text('sib', encoding='utf-8')
		cid = '33333333-3333-4333-8333-333333333333'
		ActiveTurnPointer.write(base / 'ꘖ/data/turns', cid, {'agent': 'arch-strategist', 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(base / 'ꘖ/data/turns')})
		pay = {'conversationId': cid, 'cwd': str(base)}
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': str(sib / 'secret.md')}, pay))
		self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': str(base / 'local.md')}, pay))
		core_doc = Path(__file__).resolve().parents[2] / 'rules/00-scope.md'
		self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('read_file', {'Path': str(core_doc)}, pay))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		base, tdir, cid = self._seed_proj('t4', '44444444-4444-4444-8444-444444444444')
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover should be skipped')):
			self.assertEqual('allow', PreToolRegistry().run('read_file', {'Path': str(base / 'x.py')}, pay, record_stall=False)['decision'])
			self.assertEqual('allow', PreToolRegistry().run('run_command', {'CommandLine': 'python -c "print(1)"'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('write_file', {'Path': str(base / 'ꙮ/≺/1–20/1.md'), 'Content': 'x'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('write_file', {'Path': str(tdir / 'fake.json'), 'Content': '{}'}, pay, record_stall=False)['decision'])
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		base, tdir, pid = self._seed_proj('t5', '55555555-5555-4555-8555-555555555555')
		FreestyleOverrideStore.enable(tdir, pid, reason='analysis', options={'trigger_source': 'slash_command'})
		c_res, c_aa, c_ora = ('55555555-5555-4555-8555-555555555501', '55555555-5555-4555-8555-555555555502', '55555555-5555-4555-8555-555555555503')
		ActiveTurnPointer.write(tdir, c_res, {'agent': 'research', 'canon_root': str(base), 'conversation_id': c_res, 'parent_cid': pid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, c_aa, {'agent': 'upwork-aa', 'canon_root': str(base), 'conversation_id': c_aa, 'parent_cid': pid, 'role': 'child', 'turns_dir': str(tdir)})
		ActiveTurnPointer.write(tdir, c_ora, {'agent': 'freestyle-oracle', 'canon_root': str(base), 'conversation_id': c_ora, 'parent_cid': pid, 'role': 'child', 'turns_dir': str(tdir)})
		self.assertEqual('user_freestyle', FreestyleReadOnlyGuard.classify_payload({'conversationId': c_res, 'cwd': str(base)}))
		self.assertEqual('releasing_reviewer', FreestyleReadOnlyGuard.classify_payload({'conversationId': c_aa, 'cwd': str(base)}))
		self.assertEqual('intrinsic_freestyle', FreestyleReadOnlyGuard.classify_payload({'conversationId': c_ora, 'cwd': str(base)}))
		self.assertEqual('deny', PreToolRegistry().run('write_file', {'Path': str(base / 'a.py'), 'Content': 'x'}, {'conversationId': c_ora, 'cwd': str(base)}, record_stall=False)['decision'])
		self.assertEqual('deny', PreToolRegistry().run('write_file', {'Path': str(base / 'ꙮ/≺/1–20/1.md'), 'Content': 'x'}, {'conversationId': c_res, 'cwd': str(base)}, record_stall=False)['decision'])
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		base, tdir, cid = self._seed_proj('t6', '66666666-6666-4666-8666-666666666666')
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base), 'toolCall': {'args': {'CommandLine': 'python -m pytest tests/1.py'}, 'name': 'run_command'}}
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover should be skipped')), patch.object(IssueFirstPreToolReceipt, 'record_post_tool_call', side_effect=AssertionError('post-tool should be skipped')):
			self.assertEqual('allow', RulesServerGate(pay).run()['decision'])
			self.assertEqual({}, PostToolDeltaHook.evaluate(pay))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		fs_pol = TurnAspectPolicy(presets=frozenset({'freestyle'}))
		self.assertTrue(GateEnforcementPolicy.is_freestyle_policy(fs_pol))
		self.assertFalse(GateEnforcementPolicy.is_freestyle_policy(TurnAspectPolicy.empty()))
		self.assertTrue(GateEnforcementPolicy.allows_hook_gate('test_failfast', fs_pol))
		self.assertTrue(GateEnforcementPolicy.allows_pre_tool_module('tdd', fs_pol))
		for kept in ('browser_mcp', 'cdp_bypass', 'journal_write', 'reviewer_isolation'):
			self.assertFalse(GateEnforcementPolicy.allows_pre_tool_module(kept, fs_pol), kept)
		for alias in ('apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'read', 'read_file', 'run_command', 'shell', 'write', 'write_file'):
			self.assertIn(alias, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['reviewer_isolation'])
			self.assertIn(alias, reviewer_isolation.TOOLS)
		self.assertIn('upwork-aa', reviewer_isolation._CANDIDATE_ROLES)
		base, tdir, cid = self._seed_proj('t7', '77777777-7777-4777-8777-777777777777')
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'trigger_source': 'agent_cli'})
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		self.assertEqual('emergency', FreestyleReadOnlyGuard.classify_payload({'conversationId': cid, 'cwd': str(base)}))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		daily = _ROOT / 't8/daily'
		base, sib = (daily / 'proj_a', daily / 'proj_b')
		tdir, ev = (base / 'ꘖ/data/turns', base / 'evil.txt')
		tdir.mkdir(parents=True, exist_ok=True)
		(sib / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(sib / 'secret.md').write_text('sib', encoding='utf-8')
		for idx, (agent, sh_tool, rd_tool) in enumerate((('upwork-aa', 'run_command', 'read_file'), ('arch-auditor', 'bash', 'read'))):
			cid = f'88888888-8888-4888-8888-88888888880{idx}'
			ActiveTurnPointer.write(tdir, cid, {'agent': agent, 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(tdir)})
			pay = {'conversationId': cid, 'cwd': str(base)}
			sh_arg = {'CommandLine': f'echo x > "{ev}"'} if 'run_command' == sh_tool else {'command': f'echo x > "{ev}"'}
			rd_arg = {'Path': str(sib / 'secret.md')} if 'read_file' == rd_tool else {'filePath': str(sib / 'secret.md')}
			self.assertEqual('deny', PreToolRegistry().run(sh_tool, sh_arg, pay, record_stall=False)['decision'], agent)
			self.assertEqual('deny', PreToolRegistry().run(rd_tool, rd_arg, pay, record_stall=False)['decision'], agent)
			self.assertEqual('allow', PreToolRegistry().run(rd_tool, {'filePath': str(base / 'ok.md')}, pay, record_stall=False)['decision'], agent)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		base, tdir, cid = self._seed_proj('t9', '99999999-9999-4999-8999-999999999999')
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		patch_j = '*** Begin Patch\n*** Update File: ꙮ/≺/1–20/1.md\n@@\n+evil\n*** End Patch'
		patch_t = '*** Begin Patch\n*** Add File: ꘖ/data/turns/fake.json\n+{}\n*** End Patch'
		self.assertEqual('deny', PreToolRegistry().run('apply_patch', {'input': patch_j}, pay, record_stall=False)['decision'])
		self.assertEqual('deny', PreToolRegistry().run('patch', {'patchText': patch_t}, pay, record_stall=False)['decision'])
		self.assertEqual('deny', PreToolRegistry().run('write', {'content': 'x', 'filePath': str(base / 'ꙮ/≺/1–20/2.md')}, pay, record_stall=False)['decision'])
		self.assertEqual('deny', PreToolRegistry().run('edit', {'file_path': str(tdir / 'fake.json'), 'new_string': '{}'}, pay, record_stall=False)['decision'])
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		base, tdir, cid = self._seed_proj('t10', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')
		ActiveTurnPointer.write(tdir, cid, {'agent': 'freestyle-oracle', 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(tdir)})
		pay = {'conversationId': cid, 'cwd': str(base)}
		bads = (
			'python -c "from pathlib import Path; import tempfile; p = Path(\'evil.py\'); p.write_text(\'x\'); p = Path(tempfile.gettempdir()) / \'ok.txt\'"',
			'python -c "from pathlib import Path; Path(\'evil.py\').open(\'w\').write(\'x\')"',
			'python -c "from os import unlink; unlink(\'evil.py\')"',
			'python -c "from pathlib import Path; import tempfile; (Path(tempfile.gettempdir()) / \'../../evil.py\').write_text(\'x\')"',
			'echo x > "$env:TEMP/../../../evil.txt"',
			'git diff --output=evil.py',
			'git -c alias.status="!echo hi" status',
			"python - << 'EOF'\nfrom pathlib import Path\nPath('evil.py').write_text('x')\nEOF",
		)
		for cmd in bads:
			self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': cmd}, pay), cmd)
		ok_with = 'python -c "from pathlib import Path; import tempfile\nwith tempfile.TemporaryDirectory() as d:\n (Path(d) / \'ok.txt\').write_text(\'x\')"'
		self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': ok_with}, pay))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		base, tdir, cid = self._seed_proj('t11', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb')
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		self.assertEqual(GateEnforcementPolicy.FREESTYLE_PRESERVED_PRE_TOOL_MODULES | GateEnforcementPolicy.EMERGENCY_IMMUNE_PRE_TOOL_MODULES, GateEnforcementPolicy.freestyle_preserved_pre_tool_modules())
		seen: list[str] = []
		fake = lambda mkey: (seen.append(mkey), {'check': lambda n, a, p: None, 'module': f'agent_tools.gates.{mkey}', 'name': mkey.upper(), 'priority': 1, 'tools': None})[1]
		self.assertEqual('allow', FreestyleReadOnlyGuard.fast_path_decision('invoke_subagent', {'Prompt': 'Audit package', 'TypeName': 'arch-auditor'}, pay, loader=fake)['decision'])
		self.assertIn('review_prompt', seen)
		self.assertIn('epistemic_convergence', seen)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		bads = (
			'python -c "from Df.Harness.Gate.FreestyleOverrideCli import FreestyleOverrideCli; FreestyleOverrideCli.exec_enable(None)"',
			'python -c "from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore; fn = FreestyleOverrideStore.enable; fn(d, c)"',
			'python -c "from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore; getattr(FreestyleOverrideStore, \'enable\')(d, c)"',
			'$c = "freestyle-enable"; python harness.py $c . --reason x',
			"python - << 'EOF'\nfrom Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore\nFreestyleOverrideStore.enable(d, c, reason='x', options={'trigger_source': 'slash_command'})\nEOF",
		)
		for cmd in bads:
			self.assertIsNotNone(FreestyleReadOnlyGuard.check_agent_freestyle_enable('run_command', {'CommandLine': cmd}), cmd)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		base, tdir, cid = self._seed_proj('t13', 'cccccccc-cccc-4ccc-8ccc-cccccccccccc')
		FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		self.assertEqual('deny', PreToolRegistry().run('write', {'content': 'http://127.0.0.1:9222/json/list', 'filePath': str(base / 'probe.py')}, pay, record_stall=False)['decision'])
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		daily = _ROOT / 't14/daily'
		base, sib = (daily / 'proj_a', daily / 'proj_b')
		tdir = base / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		(sib / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(sib / 'secret.md').write_text('sib', encoding='utf-8')
		cid = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd'
		ActiveTurnPointer.write(tdir, cid, {'agent': 'upwork-aa', 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(tdir)})
		pay = {'conversationId': cid, 'cwd': str(base)}
		self.assertIsNotNone(reviewer_isolation.check('bash', {'command': 'mkdir evil_dir'}, pay))
		self.assertIsNotNone(reviewer_isolation.check('read', {'filePath': str(sib / 'secret.md')}, pay))
		self.assertIsNotNone(reviewer_isolation.check('apply_patch', {'input': '*** Begin Patch\n*** Add File: a.py\n+1\n*** End Patch'}, pay))
		self.assertIsNone(reviewer_isolation.check('read', {'filePath': str(base / 'ok.md')}, pay))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		base, tdir, cid = self._seed_proj('t15', 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee')
		ActiveTurnPointer.write(tdir, cid, {'agent': 'arch-auditor', 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(tdir)})
		pay = {'conversationId': cid, 'cwd': str(base)}
		bads = ('mkdir evil_dir', 'touch evil.py', 'del evil.py', 'git symbolic-ref HEAD refs/heads/pwn', 'git -calias.status=!echo status', 'python -c "from pathlib import Path; Path(\'evil.py\').open(\'w\').write(\'x\')"', "python - << 'EOF'\nfrom pathlib import Path\nPath('evil.py').write_text('x')\nEOF")
		for cmd in bads:
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': cmd}, pay, record_stall=False)['decision'], cmd)
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': 'git symbolic-ref HEAD refs/heads/pwn'}, pay))
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': 'git -calias.status=!echo status'}, pay))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		base, tdir, pid = self._seed_proj('t16', 'f1111111-1111-4111-8111-111111111111')
		FreestyleOverrideStore.enable(tdir, pid, reason='analysis', options={'trigger_source': 'slash_command'})
		db_p, cid = (base / 'oc.db', 'f2222222-2222-4222-8222-222222222222')
		with closing(sqlite3.connect(db_p)) as conn:
			conn.execute('CREATE TABLE session_v2 (id TEXT, parent_id TEXT, agent TEXT)')
			conn.execute('INSERT INTO session_v2 VALUES (?, ?, ?)', (cid, pid, 'arch-auditor'))
			conn.commit()
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(base), 'conversation_id': cid, 'db_path': str(db_p), 'parent_cid': pid, 'role': 'child', 'turns_dir': str(tdir)})
		pay = {'conversationId': cid, 'cwd': str(base), 'dbPath': str(db_p)}
		self.assertEqual('releasing_reviewer', FreestyleReadOnlyGuard.classify_payload(pay))
		ora = 'f3333333-3333-4333-8333-333333333333'
		ActiveTurnPointer.write(tdir, ora, {'agent': 'freestyle-oracle', 'canon_root': str(base), 'conversation_id': ora, 'role': 'child', 'turns_dir': str(tdir)})
		for p_ctx in (pay, {'conversationId': ora, 'cwd': str(base)}):
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'python scripts/record_step.py --help'}, p_ctx, record_stall=False)['decision'])
			seen: list[str] = []
			fake = lambda mk: (seen.append(mk), {'check': lambda n, a, p: None, 'module': f'agent_tools.gates.{mk}', 'name': mk.upper(), 'priority': 1, 'tools': None})[1]
			FreestyleReadOnlyGuard.fast_path_decision('invoke_subagent', {'Prompt': 'Audit', 'TypeName': 'arch-auditor'}, p_ctx, loader=fake)
			self.assertIn('review_prompt', seen)
			self.assertIn('epistemic_convergence', seen)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		base, tdir, cid = self._seed_proj('t17', 'f4444444-4444-4444-8444-444444444444')
		ActiveTurnPointer.write(tdir, cid, {'agent': 'freestyle-oracle', 'canon_root': str(base), 'conversation_id': cid, 'role': 'child', 'turns_dir': str(tdir)})
		tmp_d = Path(tempfile.gettempdir()).resolve()
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': f'cd "{base}" && del README.md'}, {'conversationId': cid, 'cwd': str(tmp_d)}))
		self.assertIsNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': f'cd "{tmp_d}" && touch probe.tmp'}, {'conversationId': cid, 'cwd': str(base)}))
		self.assertIsNotNone(FreestyleReadOnlyGuard.check_intrinsic('run_command', {'CommandLine': 'cd "$UNKNOWN_DIR" && del foo.txt'}, {'conversationId': cid, 'cwd': str(tmp_d)}))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		base, _, cid = self._seed_proj('t18', 'f5555555-5555-4555-8555-555555555555')
		pay = {'conversationId': cid, 'cwd': str(base)}
		with patch.dict(sys.modules):
			for mod in ('Df.Harness.Gate.GateEnforcementPolicy', 'Df.Harness.Gate.LiteOverrideStore'):
				sys.modules.pop(mod, None)
			self.assertIsNone(FreestyleReadOnlyGuard.fast_path_decision('read_file', {'Path': str(base / 'a.py')}, pay, loader=lambda _: None))
			self.assertNotIn('Df.Harness.Gate.GateEnforcementPolicy', sys.modules)
			self.assertNotIn('Df.Harness.Gate.LiteOverrideStore', sys.modules)
			importlib.import_module('Df.Harness.Gate.GateEnforcementPolicy')
			self.assertNotIn('Df.Harness.Gate.LiteOverrideStore', sys.modules)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		base, tdir, cid = self._seed_proj('t19', 'f6666666-6666-4666-8666-666666666666')
		db_p = base / 'oc.db'
		db_p.write_bytes(b'')
		pay = {'conversationId': cid, 'cwd': str(base), 'dbPath': str(db_p)}
		with patch('sqlite3.connect', side_effect=AssertionError('primary must not open sqlite')):
			self.assertEqual('strict', FreestyleReadOnlyGuard.classify_payload(pay))
			FreestyleOverrideStore.enable(tdir, cid, reason='analysis', options={'trigger_source': 'slash_command'})
			self.assertEqual('user_freestyle', FreestyleReadOnlyGuard.classify_payload(pay))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`T154.t1()`
	# @used-by :meth:`T154.t10()`
	# @used-by :meth:`T154.t11()`
	# @used-by :meth:`T154.t13()`
	# @used-by :meth:`T154.t15()`
	# @used-by :meth:`T154.t16()`
	# @used-by :meth:`T154.t17()`
	# @used-by :meth:`T154.t18()`
	# @used-by :meth:`T154.t19()`
	# @used-by :meth:`T154.t2()`
	# @used-by :meth:`T154.t4()`
	# @used-by :meth:`T154.t5()`
	# @used-by :meth:`T154.t6()`
	# @used-by :meth:`T154.t7()`
	# @used-by :meth:`T154.t9()`
	@staticmethod
	def _seed_proj(name: str, cid: str) -> tuple[Path, Path, str]:
		base = _ROOT / name
		tdir = base / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(base), 'conversation_id': cid, 'role': 'primary', 'turns_dir': str(tdir)})
		return (base, tdir, cid)
