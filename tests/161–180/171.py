# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.NativeRole import NativeRole
from Df.Harness.Config.NativeProfile.Plan import Plan
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.SubagentConcurrencyPreToolGate import SubagentConcurrencyPreToolGate
from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
from Df.Harness.lib.native_ag_plan import dfh_shared_native_outputs
from Df.Harness.lib.native_codex_roles import dfh_retire_shared_roles
from Df.Harness.lib import native_links as _nl
import atexit
import importlib
import tempfile
import unittest
_WARM = tuple((importlib.import_module(m) for m in ('Df.Harness.Gate.RulesManifest', 'Df.Harness.lib.native_opencode_plan', 'agent_tools.arch.native_role', 'agent_tools.rules_manifest')))
# 2026-12-30
# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
# https://github.com/dmitry-ai/harness/issues/1350
class T171(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		prim, canon = T171._SEEDS['t1']
		ag_cfg = {'roles': {'AA': {'agent': 'upwork-aa', 'selection': 'parent'}, 'ORACLE': {'agent': 'freestyle-oracle', 'selection': 'parent'}}, 'subagents': {'selection': 'parent'}}
		out: dict[Path, str] = {}
		NativeRole().populate_antigravity(out, prim, canon, ag_cfg)
		aa = out[prim / 'agents/upwork-aa.md']
		ora = out[prim / 'agents/freestyle-oracle.md']
		self.assertTrue('excludeDefaultComponents: true' in aa and 'tools: [read_file, run_command, manage_task]' in aa and ('--no-optional-locks' in aa))
		self.assertTrue('excludeDefaultComponents: true' in ora and 'search_web' in ora and 'agents/freestyle-oracle-protocol.md' in ora and ('--no-optional-locks' in ora))
		self.assertNotIn('edit_file', aa + ora)
		self.assertNotIn('write_file', aa + ora)
		with self.assertRaises(ValueError):
			NativeRole().populate_antigravity({}, prim, canon, {'roles': {'ORACLE': {'agent': '../bad'}}})
		with self.assertRaises(ValueError):
			NativeRole().populate_antigravity({}, prim, canon, {'roles': {'AA': {'agent': 'arch-auditor'}, 'ARCH': {'agent': 'arch-auditor'}}})
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		prim, canon = T171._SEEDS['t2']
		oc_cfg = {'roles': {'AA': {'agent': 'upwork-aa'}, 'ARCH': {'agent': 'arch-auditor'}, 'BUILDER': {'agent': 'code-worker'}, 'ORACLE': {'agent': 'freestyle-oracle'}, 'STRATEGIST': {'agent': 'arch-strategist'}}, 'subagents': {'selection': 'parent'}}
		out: dict[Path, str] = {}
		NativeRole.populate_opencode(out, prim, canon, oc_cfg)
		ora = out[prim / 'platforms/opencode/agents/freestyle-oracle.md']
		self.assertTrue('mode: subagent' in ora and 'effect: deny' in ora and 'agents/freestyle-oracle-protocol.md' in ora and ('11-code-formatting.md' not in ora))
		for agent in ('arch-auditor', 'arch-strategist', 'freestyle-oracle', 'upwork-aa'):
			body = out[prim / f'platforms/opencode/agents/{agent}.md']
			self.assertTrue('mode: subagent' in body and 'effect: deny' in body and '--no-optional-locks' in body and ('11-code-formatting.md' not in body), agent)
		self.assertTrue(all(('mode: primary' not in body for body in out.values())))
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		prim, _ = T171._SEEDS['t3']
		roles = {'AA': {'agent': 'upwork-aa', 'selection': 'parent'}, 'ARCH': {'agent': 'arch-auditor', 'selection': 'parent'}, 'BUILDER': {'agent': 'code-worker', 'selection': 'parent'}, 'ORACLE': {'agent': 'freestyle-oracle', 'selection': 'parent'}, 'STRATEGIST': {'agent': 'arch-strategist', 'selection': 'parent'}}
		rt = {'platforms': {'codex': {'roles': roles, 'subagents': {'selection': 'parent'}}, 'opencode': {'roles': roles, 'subagents': {'selection': 'parent'}}}, 'version': 2}
		with patch('Df.Harness.lib.native_ag_plan.CacheStore') as m_cs:
			m_cs.return_value.run.return_value = prim
			out = dfh_shared_native_outputs(prim, settings_fn=lambda _p=None: rt)
		for agent in ('arch-auditor', 'arch-strategist', 'freestyle-oracle', 'upwork-aa'):
			body = out[prim / f'platforms/codex/agents/{agent}.toml']
			self.assertNotIn('platforms/codex/AGENTS.md', body)
			self.assertIn('--no-optional-locks', body)
		self.assertIn('agents/freestyle-oracle-protocol.md', out[prim / 'platforms/codex/agents/freestyle-oracle.toml'])
		self.assertIn('platforms/codex/AGENTS.md', out[prim / 'platforms/codex/agents/code-worker.toml'])
	# 2026-12-30
	# "Retire AF role from runtime.json and auto-clean generated AF manifests":
	# https://github.com/dmitry-ai/harness/issues/1352
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		self.assertEqual(('agents/af-worker.md', 'platforms/opencode/agents/af-worker.md', 'platforms/codex/agents/upwork-af.toml'), _nl.RETIRED_GENERATED_ROLE_FILES)
		prim, _ = T171._SEEDS['t4']
		ag_p, oc_p, cx_p = (prim / 'agents/af-worker.md', prim / 'platforms/opencode/agents/af-worker.md', prim / 'platforms/codex/agents/upwork-af.toml')
		for p, txt in ((ag_p, '---\nname: af-worker\n---\n<!-- https://github.com/dmitry-ai/harness/issues/217 -->\n'), (oc_p, '---\nname: af-worker\n---\n<!-- https://github.com/dmitry-ai/harness/issues/693 -->\n'), (cx_p, 'custom manual text\n')):
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_text(txt, encoding='utf-8')
		plan = Plan()
		dfh_retire_shared_roles(plan, prim, {'profiles': {}, 'shared': {}})
		self.assertIsNone(plan.files[_nl.dfh_absolute(ag_p)][1])
		self.assertIsNone(plan.files[_nl.dfh_absolute(oc_p)][1])
		self.assertNotIn(_nl.dfh_absolute(cx_p), plan.files)
		self.assertTrue(any(('upwork-af.toml' in msg['file'] for msg in plan.issues)))
		plan_act = Plan()
		plan_act.shared[str(_nl.dfh_absolute(ag_p))] = 'h'
		dfh_retire_shared_roles(plan_act, prim, {'profiles': {}, 'shared': {}})
		self.assertNotIn(_nl.dfh_absolute(ag_p), plan_act.files)
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertEqual('ORACLE', WorkerRoleClassifier.classify_role('antigravity', 'freestyle-oracle'))
		self.assertEqual('AA', WorkerRoleClassifier.classify_role('antigravity', 'upwork-aa'))
		self.assertTrue(WorkerRoleClassifier.is_aa_child('antigravity', 'upwork-aa'))
		self.assertTrue(WorkerRoleClassifier.is_aa_child('antigravity', 'self'))
		self.assertFalse(WorkerRoleClassifier.is_aa_child('antigravity', 'freestyle-oracle'))
		self.assertFalse(WorkerRoleClassifier.is_aa_child('opencode', 'freestyle-oracle'))
		self.assertIsNone(WorkerRoleClassifier.spawn_step_bucket('{"subagent_type": "freestyle-oracle"}'))
		self.assertEqual('aa_subagent_steps', WorkerRoleClassifier.spawn_step_bucket('{"subagent_type": "upwork-aa"}'))
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		prim, _ = T171._SEEDS['t6']
		(prim / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		pay = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(prim), 'model': 'gemini-4-neon', 'transcriptPath': str(prim / 'profiles/Antigravity-A7/home/.gemini/antigravity/brain/11111111-1111-4111-8111-111111111111/.system_generated/logs/transcript_full.jsonl')}
		low_q = {'quota_summary': {'response': {'groups': [{'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': 0.1, 'resetTime': '2026-12-31T00:00:00Z', 'window': '5h'}], 'label': 'Gemini Models'}]}}}
		hi_q = {'quota_summary': {'response': {'groups': [{'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': 0.9, 'resetTime': '2026-12-31T00:00:00Z', 'window': '5h'}], 'label': 'Gemini Models'}]}}}
		g_low = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329600.0, quota_fn=lambda: low_q, running_fn=lambda _p, _c: 0)
		self.assertIsNotNone(g_low.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'af-worker'}, pay))
		self.assertIsNotNone(g_low.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'upwork-af'}, pay))
		self.assertIsNone(g_low.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'freestyle-oracle'}, pay))
		g_low_1 = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329700.0, quota_fn=lambda: low_q, running_fn=lambda _p, _c: 1)
		self.assertIsNotNone(g_low_1.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'freestyle-oracle'}, pay))
		g_hi_1 = SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329800.0, quota_fn=lambda: hi_q, running_fn=lambda _p, _c: 1)
		self.assertIsNone(g_hi_1.check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'freestyle-oracle'}, pay))
		with patch.object(FreestyleReadOnlyGuard, 'classify_payload', return_value='user_freestyle'):
			self.assertIsNone(g_low_1.check('invoke_subagent', {'Subagents': [{'TypeName': 'freestyle-oracle'}] * 3}, pay))
	# 2026-12-30
	# "Enforce quota-gated ORACLE concurrency and upwork-aa role classification":
	# https://github.com/dmitry-ai/harness/issues/1353
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		prim, _ = T171._SEEDS['t7']
		(prim / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		oc_pay = {'cwd': str(prim), 'dbPath': str(prim / 'OpenCode-A6/opencode.db'), 'sessionId': 'ses_o1'}
		ag_pay = {'conversationId': '22222222-2222-4222-8222-222222222222', 'cwd': str(prim), 'model': 'gemini-4-neon', 'transcriptPath': str(prim / 'profiles/Antigravity-A7/home/.gemini/antigravity/brain/22222222-2222-4222-8222-222222222222/.system_generated/logs/transcript_full.jsonl')}
		self.assertIsNone(SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329900.0, running_fn=lambda _p, _c: 0).check('subagent', {'agent': 'freestyle-oracle'}, oc_pay))
		self.assertIsNotNone(SubagentConcurrencyPreToolGate(now_fn=lambda: 1798329950.0, running_fn=lambda _p, _c: 1).check('subagent', {'agent': 'freestyle-oracle'}, oc_pay))
		self.assertIsNotNone(SubagentConcurrencyPreToolGate(now_fn=lambda: 1798330000.0, quota_fn=lambda: None, running_fn=lambda _p, _c: 1).check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'freestyle-oracle'}, ag_pay))
		self.assertIsNotNone(SubagentConcurrencyPreToolGate(now_fn=lambda: 1798330050.0, quota_fn=lambda: {'quota_summary': {'response': {'groups': []}}}, running_fn=lambda _p, _c: 1).check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'freestyle-oracle'}, ag_pay))
		self.assertIsNotNone(SubagentConcurrencyPreToolGate(now_fn=lambda: 1798330100.0, running_fn=lambda _p, _c: 1).check('invoke_subagent', {'Model': 'inherit', 'TypeName': 'freestyle-oracle'}, {}))
	# 2026-12-30
	# "Validate isolated role manifests and retired AF cleanup in DoctorAuditor":
	# https://github.com/dmitry-ai/harness/issues/1354
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		prim, rt = T171._seed_doctor_primary(T171._tmp_root('t8'))
		for plat in ('antigravity', 'codex', 'opencode'):
			rep = T171._run_doctor(prim, rt, plat)
			self.assertTrue(rep['valid'] and rep['arch_auditor']['valid'] and rep['arch_strategist']['valid'] and rep['freestyle_oracle']['valid'] and rep['upwork_aa']['valid'] and rep['retired_roles']['valid'], (plat, rep))
		af_p = prim / 'agents/af-worker.md'
		af_p.write_text('---\nname: af-worker\n---\n', encoding='utf-8')
		rep_af = T171._run_doctor(prim, rt, 'antigravity')
		self.assertFalse(rep_af['valid'] or rep_af['retired_roles']['valid'])
		self.assertIn('agents/af-worker.md', rep_af['retired_roles']['present'])
	# 2026-12-30
	# "Validate isolated role manifests and retired AF cleanup in DoctorAuditor":
	# https://github.com/dmitry-ai/harness/issues/1354
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		prim, rt = T171._seed_doctor_primary(T171._tmp_root('t9'))
		(prim / 'agents/upwork-aa.md').write_text('---\nname: upwork-aa\ntools: [read_file, run_command]\n---\n', encoding='utf-8')
		rep_ag = T171._run_doctor(prim, rt, 'antigravity')
		self.assertFalse(rep_ag['valid'] or rep_ag['upwork_aa']['valid'])
		(prim / 'platforms/opencode/agents/freestyle-oracle.md').write_text('---\nname: freestyle-oracle\nmode: primary\npermissions:\n  - action: edit\n    resource: "*"\n    effect: deny\n---\n', encoding='utf-8')
		rep_oc = T171._run_doctor(prim, rt, 'opencode')
		self.assertFalse(rep_oc['valid'] or rep_oc['freestyle_oracle']['valid'])
		(prim / 'platforms/codex/agents/freestyle-oracle.toml').write_text('name = "freestyle-oracle"\ndeveloper_instructions = "Read platforms/codex/AGENTS.md"\n', encoding='utf-8')
		rep_cx = T171._run_doctor(prim, rt, 'codex')
		self.assertFalse(rep_cx['valid'] or rep_cx['freestyle_oracle']['valid'])
	# 2026-12-31
	# "Detect and repair NUL-corrupted tracked files in doctor --repair":
	# https://github.com/dmitry-ai/harness/issues/1448
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		prim, rt = T171._seed_doctor_primary(T171._tmp_root('t10'))
		p_ok = {'discovered_overlays': [], 'issues': [], 'registry_file': 'paths.json', 'valid': True}
		manifest = prim / 'agents/upwork-aa.md'
		good_raw = manifest.read_bytes()
		manifest.write_bytes(b'\x00' * 32)
		order: list[str] = []
		# @used-by :meth:`T171.t10()`
		def _fake_repair(_p: Path, *, repair: bool=False) -> dict:
			order.append(f'repair:{repair}')
			if repair:
				manifest.write_bytes(good_raw)
			return {'checked': True, 'corrupted': ['agents/upwork-aa.md'], 'failed': [], 'repaired': ['agents/upwork-aa.md'] if repair else [], 'valid': repair}
		with patch('Df.Harness.Upwork.DoctorAuditor.platform_name', return_value='antigravity'), patch('Df.Harness.Upwork.DoctorAuditor.role_settings', return_value={'selection': 'parent'}), patch('agent_tools.path_registry.load_registry', return_value={}), patch('agent_tools.path_registry.paths_report', return_value=p_ok), patch('agent_tools.rules_manifest.validate_shared_rules_for_doctor', side_effect=lambda _p: (order.append('rules') or ([], {}, {}))), patch('Df.Harness.Upwork.DoctorAuditor.LkgConfigHealer.repair_nul_tracked_files', side_effect=_fake_repair):
			aud = DoctorAuditor(prim, settings_fn=lambda _p=None: rt, check_global_fn=lambda **_k: {'valid': True})
			r_chk, r_rep = (aud.audit(repair=False), aud.audit(repair=True))
		self.assertEqual((False, False, True, True, ['repair:False', 'rules', 'repair:True', 'rules']), (r_chk['valid'], r_chk['upwork_aa']['valid'], r_rep['valid'], r_rep['upwork_aa']['valid'], order))
	# 2026-12-31
	# "Detect and repair NUL-corrupted tracked files in doctor --repair":
	# https://github.com/dmitry-ai/harness/issues/1448
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		prim, rt = T171._seed_doctor_primary(T171._tmp_root('t11'))
		bad_nul = {'checked': True, 'corrupted': ['rules/00-scope.md'], 'failed': [], 'repaired': [], 'valid': False}
		ok_nul = {'checked': True, 'corrupted': [], 'failed': [], 'repaired': [], 'valid': True}
		with patch('agent_tools.rules_manifest.validate_shared_rules_for_doctor', side_effect=ValueError('missing trigger')):
			with patch('Df.Harness.Upwork.DoctorAuditor.LkgConfigHealer.repair_nul_tracked_files', return_value=bad_nul):
				rep = DoctorAuditor(prim, settings_fn=lambda _p=None: rt, check_global_fn=lambda **_k: {'valid': True}).audit(repair=False)
			with patch('Df.Harness.Upwork.DoctorAuditor.LkgConfigHealer.repair_nul_tracked_files', return_value=ok_nul), self.assertRaises(ValueError):
				DoctorAuditor(prim, settings_fn=lambda _p=None: rt, check_global_fn=lambda **_k: {'valid': True}).audit(repair=False)
		self.assertEqual((False, ['rules/00-scope.md'], True), (rep['valid'], rep['nul_tracked_files']['corrupted'], 'missing trigger' in rep['error']))
	# 2026-12-30
	# "Validate isolated role manifests and retired AF cleanup in DoctorAuditor":
	# https://github.com/dmitry-ai/harness/issues/1354
	# @used-by :meth:`T171.t8()`
	# @used-by :meth:`T171.t9()`
	@staticmethod
	def _run_doctor(prim: Path, rt: dict, plat: str) -> dict:
		p_ok = {'discovered_overlays': [], 'issues': [], 'registry_file': 'paths.json', 'valid': True}
		with patch('Df.Harness.Upwork.DoctorAuditor.platform_name', return_value=plat), patch('Df.Harness.Upwork.DoctorAuditor.role_settings', return_value={'selection': 'parent'}), patch('agent_tools.path_registry.load_registry', return_value={}), patch('agent_tools.path_registry.paths_report', return_value=p_ok), patch('agent_tools.rules_manifest.validate_shared_rules_for_doctor', return_value=([], {}, {})):
			return DoctorAuditor(prim, settings_fn=lambda _p=None: rt, check_global_fn=lambda **_k: {'valid': True}).audit()
	# 2026-12-30
	# "Validate isolated role manifests and retired AF cleanup in DoctorAuditor":
	# https://github.com/dmitry-ai/harness/issues/1354
	# @used-by :meth:`T171.t10()`
	# @used-by :meth:`T171.t11()`
	# @used-by :meth:`T171.t8()`
	# @used-by :meth:`T171.t9()`
	@staticmethod
	def _seed_doctor_primary(base: Path) -> tuple[Path, dict]:
		prim, _ = T171._seed_primary(base)
		roles = {'AA': {'agent': 'upwork-aa', 'selection': 'parent'}, 'ARCH': {'agent': 'arch-auditor', 'selection': 'parent'}, 'BUILDER': {'agent': 'code-worker', 'selection': 'parent'}, 'ORACLE': {'agent': 'freestyle-oracle', 'selection': 'parent'}, 'STRATEGIST': {'agent': 'arch-strategist', 'selection': 'parent'}}
		rt = {'platforms': {p: {'adapter': p, 'enabled': True, 'instances': {}, 'roles': roles, 'subagents': {'selection': 'parent'}} for p in ('antigravity', 'codex', 'opencode')}, 'version': 2}
		with patch('Df.Harness.lib.native_ag_plan.CacheStore') as m_cs:
			m_cs.return_value.run.return_value = prim
			for out_p, body in dfh_shared_native_outputs(prim, settings_fn=lambda _p=None: rt).items():
				out_p.parent.mkdir(parents=True, exist_ok=True)
				out_p.write_text(body, encoding='utf-8')
		(prim / 'runtime.json').write_text('{"version": 2}\n', encoding='utf-8')
		return (prim, rt)
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :meth:`T171._seed_doctor_primary()`
	# @used-by tests/161–180/171.py
	@staticmethod
	def _seed_primary(base: Path) -> tuple[Path, Path]:
		prim, canon = (base / 'prim', base / 'canon')
		for d in (prim / 'rules', prim / 'platforms', prim / 'skills'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\ndescription: "Scope"\n---\n# Scope\n', encoding='utf-8')
		(prim / 'rules/11-code-formatting.md').write_text('---\ntrigger: model_decision\ndescription: "Code"\n---\n# Code\n', encoding='utf-8')
		(prim / 'platforms/codex.md').write_text('# Codex\n', encoding='utf-8')
		(prim / 'platforms/opencode.md').write_text('# OpenCode\n', encoding='utf-8')
		return (prim, canon)
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :meth:`T171.t10()`
	# @used-by :meth:`T171.t11()`
	# @used-by :meth:`T171.t8()`
	# @used-by :meth:`T171.t9()`
	# @used-by tests/161–180/171.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
T171._SEEDS = {k: T171._seed_primary(T171._tmp_root(k)) for k in ('t1', 't2', 't3', 't4', 't6', 't7')}
if '__main__' == __name__:
	unittest.main()