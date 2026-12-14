# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
_PARENT_ID = '11111111-1111-4111-8111-111111111111'
# @used-by :func:`_init_wt()`
def _git(cwd: Path, *args: str) -> str:
	proc = subprocess.run(['git', '-C', str(cwd), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False, creationflags=_NO_WINDOW)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stdout}\n{proc.stderr}')
	return proc.stdout.strip()
# @used-by :meth:`WorktreeLogicalBudgetTests.test_01_thin_agent_tools_reexports_weight_zero_only_when_paired_and_bounded()`
# @used-by :meth:`WorktreeLogicalBudgetTests.test_02_symmetric_platform_adapters_collapse_to_one_logical_unit()`
# @used-by :meth:`WorktreeLogicalBudgetTests.test_03_enforcement_passes_proposed_new_text_and_cites_consumer_first()`
# @used-by :meth:`WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
def _init_wt(base: Path) -> tuple[Path, Path]:
	repo = base / 'repo'
	repo.mkdir(parents=True, exist_ok=True)
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test User')
	_git(repo, 'remote', 'add', 'origin', 'https://github.com/dmitry-ai/harness.git')
	(repo / 'README.md').write_text('seed\n', encoding='utf-8')
	_git(repo, 'add', 'README.md')
	_git(repo, 'commit', '-m', 'seed')
	wt = base / 'wt-logical'
	_git(repo, 'worktree', 'add', '-b', 'task/logical', str(wt))
	return (repo, wt)
# @used-by :meth:`WorktreeLogicalBudgetTests.test_01_thin_agent_tools_reexports_weight_zero_only_when_paired_and_bounded()`
# @used-by :meth:`WorktreeLogicalBudgetTests.test_03_enforcement_passes_proposed_new_text_and_cites_consumer_first()`
# @used-by :meth:`WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
def _write_mod(wt: Path, rel: str, text: str) -> None:
	path = wt / rel
	path.parent.mkdir(parents=True, exist_ok=True)
	path.write_text(text, encoding='utf-8')
class WorktreeLogicalBudgetTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_thin_agent_tools_reexports_weight_zero_only_when_paired_and_bounded(self) -> None:
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		with tempfile.TemporaryDirectory() as td:
			_, wt = _init_wt(Path(td).resolve())
			domain_rel = 'scripts/Df/Harness/Arch/SamplePolicy.py'
			thin_rel = 'scripts/agent_tools/arch/sample_policy.py'
			class_rel = 'scripts/agent_tools/arch/has_class.py'
			big_rel = 'scripts/agent_tools/arch/too_big.py'
			unpaired_rel = 'scripts/agent_tools/arch/unpaired.py'
			_write_mod(wt, domain_rel, 'class SamplePolicy:\n\tpass\n')
			_write_mod(wt, thin_rel, 'from Df.Harness.Arch.SamplePolicy import SamplePolicy\ndef run():\n\treturn SamplePolicy\n')
			_write_mod(wt, class_rel, 'from Df.Harness.Arch.SamplePolicy import SamplePolicy\nclass LocalBox:\n\tpass\n')
			big_lines = ['from Df.Harness.Arch.SamplePolicy import SamplePolicy\n'] + [f'X_{i} = {i}\n' for i in range(41)]
			_write_mod(wt, big_rel, ''.join(big_lines))
			_write_mod(wt, unpaired_rel, 'from Df.Harness.Arch.OtherPolicy import OtherPolicy\ndef run():\n\treturn OtherPolicy\n')
			self.assertEqual(1, WorktreeAuditPolicy.logical_unit_count(wt, {domain_rel, thin_rel}))
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, {domain_rel, class_rel}))
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, {domain_rel, big_rel}))
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, {domain_rel, unpaired_rel}))
			self.assertEqual(1, WorktreeAuditPolicy.logical_unit_count(wt, {thin_rel}))
	# @used-by :mod:`unittest`
	def test_02_symmetric_platform_adapters_collapse_to_one_logical_unit(self) -> None:
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		with tempfile.TemporaryDirectory() as td:
			_, wt = _init_wt(Path(td).resolve())
			triple = {
				'scripts/Df/Harness/Platform/Antigravity/ReviewProver.py',
				'scripts/Df/Harness/Platform/Codex/ReviewProver.py',
				'scripts/Df/Harness/Platform/OpenCode/ReviewProver.py',
			}
			second_triple = {
				'scripts/Df/Harness/Platform/Antigravity/ProofVerifier.py',
				'scripts/Df/Harness/Platform/Codex/ProofVerifier.py',
				'scripts/Df/Harness/Platform/OpenCode/ProofVerifier.py',
			}
			self.assertEqual(1, WorktreeAuditPolicy.logical_unit_count(wt, triple))
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, triple | second_triple))
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, {'scripts/Df/Harness/Platform/Antigravity/ReviewProver.py', 'scripts/Df/Harness/Platform/Codex/ProofVerifier.py'}))
	# @used-by :mod:`unittest`
	def test_03_enforcement_passes_proposed_new_text_and_cites_consumer_first(self) -> None:
		from Df.Harness.Arch.Enforcement import Enforcement
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		with tempfile.TemporaryDirectory() as td:
			_, wt = _init_wt(Path(td).resolve())
			payload = {'conversationId': _PARENT_ID, 'cwd': str(wt), 'enforce_arch_audit': True}
			for idx in range(1, 9):
				rel = f'scripts/Df/Harness/Arch/Mod{idx}.py'
				code = f'class Mod{idx}:\n\tdef run(self):\n\t\treturn {idx}\n'
				self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / rel), 'Content': code}, payload))
				_write_mod(wt, rel, code)
				WorktreeAuditPolicy.record_allowed_worktree_edit(wt, rel)
			thin_rel = 'scripts/agent_tools/arch/mod1.py'
			thin_code = 'from Df.Harness.Arch.Mod1 import Mod1\ndef run():\n\treturn Mod1\n'
			self.assertIsNone(Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / thin_rel), 'Content': thin_code}, payload))
			err9 = Enforcement.evaluate_pre_tool_use('write_file', {'Path': str(wt / 'scripts/Df/Harness/Arch/Mod9.py'), 'Content': 'class Mod9:\n\tpass\n'}, payload)
			self.assertIn('Worktree single-pass edit budget exceeded', err9 or '')
			self.assertIn('Consumer-First (Expand -> Contract)', err9 or '')
			skill_text = (WT_ROOT / 'skills/df-architecture/SKILL.md').read_text(encoding='utf-8')
			self.assertIn('Consumer-First (Expand -> Contract)', skill_text)
	# @used-by :mod:`unittest`
	def test_04_pre_disk_write_record_and_malformed_sources_fail_closed(self) -> None:
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		with tempfile.TemporaryDirectory() as td:
			_, wt = _init_wt(Path(td).resolve())
			domain_rel = 'scripts/Df/Harness/Arch/SamplePolicy.py'
			thin_rel = 'scripts/agent_tools/arch/sample_policy.py'
			bad_utf8_rel = 'scripts/agent_tools/arch/bad_utf8.py'
			nul_rel = 'scripts/agent_tools/arch/nul_src.py'
			_write_mod(wt, domain_rel, 'class SamplePolicy:\n\tpass\n')
			WorktreeAuditPolicy.record_allowed_worktree_edit(wt, domain_rel)
			thin_code = 'from Df.Harness.Arch.SamplePolicy import SamplePolicy\ndef run():\n\treturn SamplePolicy\n'
			with patch.object(PreToolRegistry, 'discover', return_value=[{'name': 'OK', 'priority': 1, 'check': lambda *a: None, 'module': 'ext.ok', 'tools': None}]):
				PreToolRegistry().run('write_file', {'Path': str(wt / thin_rel), 'Content': thin_code}, {'cwd': str(wt)}, record_stall=False)
			tracked_doc = json.loads(WorktreeAuditPolicy.tracker_path(wt).read_text(encoding='utf-8'))
			self.assertEqual(1, tracked_doc['logical_count'])
			self.assertEqual(2, tracked_doc['count'])
			bad_p = wt / bad_utf8_rel
			bad_p.parent.mkdir(parents=True, exist_ok=True)
			bad_p.write_bytes(b'\xff\xfe\x80not-utf8')
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, {domain_rel, bad_utf8_rel}))
			self.assertEqual(2, WorktreeAuditPolicy.logical_unit_count(wt, {domain_rel, nul_rel}, content_overrides={nul_rel: 'from Df.Harness.Arch.SamplePolicy import SamplePolicy\n\x00'}))
if '__main__' == __name__:
	unittest.main()