# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Arch.NativeRole import NativeRole
from Df.Harness.Config.NativeProfile.Plan import Plan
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
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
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
	# @used-by tests/161–180/171.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
T171._SEEDS = {k: T171._seed_primary(T171._tmp_root(k)) for k in ('t1', 't2', 't3', 't4')}
if '__main__' == __name__:
	unittest.main()