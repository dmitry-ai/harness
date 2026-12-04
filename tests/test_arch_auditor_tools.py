# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from typing import override
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WT_ROOT / 'scripts'))
from Df.Harness.Arch.NativeRole import NativeRole
from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
# 2026-12-05 "Declare Antigravity arch-auditor tools frontmatter and validate in DoctorAuditor": https://github.com/dmitry-ai/harness/issues/541
class ArchAuditorToolsTests(unittest.TestCase):
	# @used-by :meth:`ArchAuditorToolsTests.test_doctor_auditor_rejects_missing_or_writable_arch_auditor_tools()`
	# @used-by :meth:`ArchAuditorToolsTests.test_doctor_auditor_validates_read_only_shell_tools_for_arch_auditor()`
	@staticmethod
	def __make_fake_primary(root: Path, auditor_text: str) -> Path:
		prim = root / 'primary'
		for sub in ('agents', 'rules', 'scripts', 'skills/upwork-init/references'):
			(prim / sub).mkdir(parents=True, exist_ok=True)
		(prim / 'agents/arch-auditor.md').write_text(auditor_text, encoding='utf-8')
		(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\n---\n# Scope\n', encoding='utf-8')
		(prim / 'scripts/README-agent-tools.md').write_text('# Tools\n', encoding='utf-8')
		(prim / 'skills/upwork-init/references/workflow.md').write_text('# Workflow\n', encoding='utf-8')
		cfg = {'version': 2, 'workspace_root': str(root), 'platforms': {'antigravity': {'surface': 'antigravity-ui', 'roles': {'AA': {'agent': 'self'}, 'ARCH': {'agent': 'arch-auditor', 'selection': 'parent'}}, 'subagents': {'selection': 'parent'}, 'delegation': {'tool': 'invoke_subagent'}}}}
		(prim / 'runtime.json').write_text(json.dumps(cfg), encoding='utf-8')
		return prim
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name)
	# @used-by :mod:`unittest`
	def test_doctor_auditor_rejects_missing_or_writable_arch_auditor_tools(self) -> None:
		no_tools = '---\nname: arch-auditor\ndescription: "Auditor"\nsubagent: true\nmainAgent: false\n---\nBody.\n'
		prim_a = self.__make_fake_primary(self.root / 'a', no_tools)
		res_a = DoctorAuditor(prim_a, check_global_fn=lambda **_kw: {'valid': True, 'issues': []}).audit()
		self.assertFalse(res_a['arch_auditor']['valid'])
		self.assertFalse(res_a['valid'])
		self.assertTrue(any(('run_command' in msg for msg in res_a['arch_auditor']['issues'])))
		writable = '---\nname: arch-auditor\ndescription: "Auditor"\ntools: [read_file, write_file, run_command]\nsubagent: true\nmainAgent: false\n---\nBody.\n'
		prim_b = self.__make_fake_primary(self.root / 'b', writable)
		res_b = DoctorAuditor(prim_b, check_global_fn=lambda **_kw: {'valid': True, 'issues': []}).audit()
		self.assertFalse(res_b['arch_auditor']['valid'])
		self.assertFalse(res_b['valid'])
		self.assertTrue(any(('write_file' in msg for msg in res_b['arch_auditor']['issues'])))
	# @used-by :mod:`unittest`
	def test_doctor_auditor_validates_read_only_shell_tools_for_arch_auditor(self) -> None:
		good = '---\nname: arch-auditor\ndescription: "Auditor"\ntools: [read_file, run_command, manage_task]\nsubagent: true\nmainAgent: false\n---\nBody.\n'
		prim = self.__make_fake_primary(self.root / 'ok', good)
		res = DoctorAuditor(prim, check_global_fn=lambda **_kw: {'valid': True, 'issues': []}).audit()
		self.assertTrue(res['arch_auditor']['valid'])
		self.assertEqual(['read_file', 'run_command', 'manage_task'], res['arch_auditor']['tools'])
		self.assertEqual([], res['arch_auditor']['issues'])
	# @used-by :mod:`unittest`
	def test_native_role_and_canonical_arch_auditor_declare_shell_tools_and_bare_json(self) -> None:
		from agent_tools import native_profiles
		outputs: dict[Path, str] = {}
		cfg = {'roles': {'ARCH': {'selection': 'parent'}}}
		NativeRole().populate_antigravity(outputs, WT_ROOT, WT_ROOT, cfg)
		generated = outputs[WT_ROOT / 'agents/arch-auditor.md']
		self.assertIn('tools: [read_file, run_command, manage_task]\n', generated)
		self.assertNotIn('write_file', generated)
		self.assertNotIn('edit_file', generated)
		self.assertIn('bare JSON', generated)
		shared = native_profiles.shared_native_outputs(WT_ROOT)
		canonical = (WT_ROOT / 'agents/arch-auditor.md').read_text(encoding='utf-8')
		self.assertEqual(shared[WT_ROOT / 'agents/arch-auditor.md'], canonical)
		protocol = (WT_ROOT / 'agents/arch-protocol.md').read_text(encoding='utf-8')
		self.assertIn('bare JSON', protocol)
if '__main__' == __name__:
	unittest.main()
