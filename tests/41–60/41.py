# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Apps.Magento.Aspect.AuthorExemplarGroundingCheck import AuthorExemplarGroundingCheck
from Df.Apps.Magento.Aspect.ForeignVendorPatchCheck import ForeignVendorPatchCheck
from Df.Apps.Magento.Aspect.MagentoDeployLockdownCheck import MagentoDeployLockdownCheck
from Df.Apps.Magento.Aspect.MagentoPhpDocStyleCheck import MagentoPhpDocStyleCheck
# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
from Df.Apps.Magento.Aspect.VendorPatchHygieneCheck import VendorPatchHygieneCheck
from Df.Harness.App.AppAspectPreToolGate import AppAspectPreToolGate
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.lib import hook_budget_ops
from agent_tools import links
from agent_tools.gates import app_aspects
# 2026-12-29
# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
# https://github.com/dmitry-ai/harness/issues/1297
import atexit
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
import importlib
import json
import tempfile
import unittest
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
class T41(unittest.TestCase):
	_EXPECTED_TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'run_command', 'shell', 'write', 'write_file', 'write_to_file'})
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-29
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
	# https://github.com/dmitry-ai/harness/issues/1297
	_td = tempfile.TemporaryDirectory()
	atexit.register(_td.cleanup)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# 2026-12-29
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
	# https://github.com/dmitry-ai/harness/issues/1297
	# 2026-12-30
	# "Enforce Magento module mirroring and optional-module compatibility":
	# https://github.com/dmitry-ai/harness/issues/1333
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	_WARM = (AuthorExemplarGroundingCheck, MagentoPhpDocStyleCheck, AppRegistry.sub_registry_for_apps(('magento',), primary=_WT), PreToolRegistry.discover(tool_name='write_file'), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), links.validate_file(_WT / 'rules/12-architecture.md', local_anchors=True, readable_links=True), tuple((importlib.import_module(m) for m in ('Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck', 'Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck', 'Df.Apps.Magento.Aspect.MagentoCoreReuseCheck', 'Df.Apps.Magento.Aspect.MagentoEnvConfigTransferCheck', 'Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck', 'Df.Apps.Magento.Aspect.PhpDiAbiCompatibilityCheck', 'Df.Apps.Magento.Aspect.PhpTestHygieneCheck', 'Df.Apps.Magento.Common.ComposerModuleLocator', 'Df.Apps.Magento.Common.MagentoProjectConfig', 'Df.Apps.Magento.Common.VendorPathClassifier', 'Df.Apps.Magento.Common.WinAdaptationCatalog', 'Df.Harness.Aspect.StageAdapter', 'Df.Harness.Command.CommandParser', 'Df.Harness.Gate.HookWorkspaceLocator', 'Df.Harness.Policy.DenialPolicyRefresher', 'agent_tools.path_registry'))))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(self._EXPECTED_TOOLS, AppAspectPreToolGate.TOOLS)
		self.assertEqual(self._EXPECTED_TOOLS, app_aspects.TOOLS)
		self.assertEqual(self._EXPECTED_TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['app_aspects'])
		specs = {s.id: s for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=self._WT)}
		fv = specs[ForeignVendorPatchCheck.ASPECT_ID]
		dl = specs[MagentoDeployLockdownCheck.ASPECT_ID]
		self.assertEqual((Polarity.DEFAULT_ENFORCED, True, frozenset({Stage.PRE_TOOL, Stage.GIT_STAGED}), self._EXPECTED_TOOLS), (fv.polarity, fv.waivable, fv.stages, fv.tool_selector))
		self.assertEqual(frozenset({'bash', 'exec_command', 'run_command', 'shell'}), dl.tool_selector)
		for tname in ('apply_patch', 'bash', 'edit', 'exec_command', 'multi_replace_file_content', 'patch', 'replace_file_content', 'shell', 'write', 'write_to_file'):
			names = [g['name'] for g in PreToolRegistry.discover(tool_name=tname)]
			self.assertIn(AppAspectPreToolGate.NAME, names, tname)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t2')
			store = self._seed_magento(root)
			bad_p = (store / 'vendor/third/pkg/Evil.php').as_posix()
			ok_d = (store / 'vendor/ngp/core/Ok.php').as_posix()
			ok_s = (store / 'vendor/mage2pro/core/Ok.php').as_posix()
			self.assertIsNotNone(AppAspectPreToolGate.check('write', {'content': '<?php', 'filePath': bad_p}, {'cwd': str(root)}))
			self.assertIsNotNone(AppAspectPreToolGate.check('edit', {'filePath': bad_p, 'newString': 'b', 'oldString': 'a'}, {'cwd': str(root)}))
			self.assertIsNotNone(AppAspectPreToolGate.check('write_to_file', {'CodeContent': '<?php', 'TargetFile': bad_p}, {'cwd': str(root)}))
			self.assertIsNotNone(AppAspectPreToolGate.check('replace_file_content', {'ReplacementContent': 'b', 'TargetContent': 'a', 'TargetFile': bad_p}, {'cwd': str(root)}))
			self.assertIsNone(AppAspectPreToolGate.check('write', {'content': '<?php', 'filePath': ok_d}, {'cwd': str(root)}))
			self.assertIsNone(AppAspectPreToolGate.check('write', {'content': '<?php', 'filePath': ok_s}, {'cwd': str(root)}))
			smug = '*** Begin Patch\n*** Add File: vendor/ngp/core/Good.php\n+<?php\n*** Add File: vendor/third/pkg/Evil.php\n+<?php\n*** End Patch'
			self.assertIsNotNone(AppAspectPreToolGate.check('apply_patch', {'input': smug}, {'cwd': str(store)}))
			gi_patch = '*** Begin Patch\n*** Update File: .gitignore\n@@\n !/vendor/legacy/kept.php\n+!/vendor/third/pkg/Evil.php\n*** End Patch'
			self.assertIsNotNone(AppAspectPreToolGate.check('apply_patch', {'input': gi_patch}, {'cwd': str(store)}))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t3')
			store = self._seed_magento(root)
			chk = ForeignVendorPatchCheck()
			mk = lambda tool, cmd, cwd: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name=tool, repo_root=str(cwd)), tool_args={'CommandLine': cmd})
			for tool, cmd, cwd in (('run_command', 'echo x >> vendor/third/pkg/B.php', store), ('bash', f'cd "{store.as_posix()}" && sed -i "s/a/b/" vendor/third/pkg/B.php', root), ('exec_command', 'rm vendor/third/pkg/B.php', store), ('bash', 'bash -c "echo x | tee vendor/third/pkg/B.php"', store), ('run_command', 'echo "!/vendor/third/pkg/B.php" >> .gitignore', store)):
				self.assertEqual(1, len(chk.evaluate(mk(tool, cmd, cwd))), cmd)
			for tool, cmd in (('bash', 'cat vendor/third/pkg/B.php'), ('run_command', 'echo x > vendor/ngp/core/A.php'), ('exec_command', 'echo x > vendor/mage2pro/core/A.php')):
				self.assertEqual((), chk.evaluate(mk(tool, cmd, store)), cmd)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t4')
			store = self._seed_magento(root)
			reg = AppRegistry.sub_registry_for_apps(('magento',), primary=self._WT)
			eng = GateEngine(reg)
			tgt_bad = TargetDescriptor(surface='code_file', path='vendor/third/pkg/B.php', repo_root=store.as_posix())
			ctx_bad = StageContext(stage=Stage.GIT_STAGED, target=tgt_bad, raw_text='<?php')
			self.assertEqual('deny', eng.evaluate(Stage.GIT_STAGED, tgt_bad, ctx_bad)['decision'])
			# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
			pol_grant = TurnAspectPolicy(grants={ForeignVendorPatchCheck.ASPECT_ID: frozenset({'any'}), VendorPatchHygieneCheck.ASPECT_ID: frozenset({'any'})})
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, tgt_bad, ctx_bad, policy=pol_grant)['decision'])
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, tgt_bad, ctx_bad, policy=TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1'))['decision'])
			tgt_gi = TargetDescriptor(surface='code_file', path='.gitignore', repo_root=store.as_posix())
			# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
			base_gi = '*\n!*/\n# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://mage2.pro/t/6229\n!/lib/legacy/kept.php\n'
			self.assertEqual('allow', eng.evaluate(Stage.GIT_STAGED, tgt_gi, StageContext(stage=Stage.GIT_STAGED, target=tgt_gi, raw_text=base_gi + '!/pub/get.php\n', baseline_text=base_gi))['decision'])
			self.assertEqual('deny', eng.evaluate(Stage.GIT_STAGED, tgt_gi, StageContext(stage=Stage.GIT_STAGED, target=tgt_gi, raw_text=base_gi + '!/vendor/third/pkg/B.php\n', baseline_text=base_gi))['decision'])
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		base = self._tmp_root('t5')
		prim = self._seed_rules_primary(base)
		ws = base / 'ws'
		ws.mkdir()
		gen_agents = f'# Codex: Upwork\n\n<!-- Generated from {prim.as_posix()}; run harness.py build-native to update. -->\n\nRun --platform codex with CODEX_THREAD_ID.\n'
		(ws / 'AGENTS.md').write_text(gen_agents, encoding='utf-8', newline='\n')
		rep_ok = RulesAuditor(prim, workspace=ws).audit()
		self.assertTrue(rep_ok['valid'] and 0 == rep_ok['workspace_auto_bytes'] and [] == rep_ok['issues'])
		(ws / 'AGENTS.md').write_text('# Codex manual\nUse CODEX_THREAD_ID.\n', encoding='utf-8', newline='\n')
		rep_man = RulesAuditor(prim, workspace=ws).audit()
		self.assertTrue((not rep_man['valid']) and any(('CROSS_PLATFORM_CODEX_LEAK' == i['code'] for i in rep_man['issues'])))
		(ws / 'AGENTS.md').write_text(gen_agents, encoding='utf-8', newline='\n')
		(ws / 'GEMINI.md').write_text('Always pass --platform codex.\n', encoding='utf-8', newline='\n')
		rep_gem = RulesAuditor(prim, workspace=ws).audit()
		self.assertTrue((not rep_gem['valid']) and any(('CROSS_PLATFORM_CODEX_LEAK' == i['code'] and 'GEMINI.md' == i['file'] for i in rep_gem['issues'])))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		base = self._tmp_root('t6')
		prim = self._seed_rules_primary(base)
		ws = base / 'proj'
		(ws / '\ua616').mkdir(parents=True)
		(ws / '.agents/rules').mkdir(parents=True)
		(ws / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		(ws / '.agents/rules/90-project.md').write_text('---\ntrigger: always_on\ndescription: "Proj"\n---\n<!-- comment -->\n# Proj\nHello.\n', encoding='utf-8', newline='\n')
		rep_bad = RulesAuditor(prim, workspace=ws).audit()
		self.assertTrue((not rep_bad['valid']) and any(('NON_STRIPPED_HTML_COMMENT' == i['code'] and '.agents/rules/90-project.md' == i['file'] for i in rep_bad['issues'])))
		(ws / '.agents/rules/90-project.md').write_text('---\ntrigger: always_on\ndescription: "Proj"\n---\n# Proj\nHello.\n', encoding='utf-8', newline='\n')
		rep_ok = RulesAuditor(prim, workspace=ws).audit()
		# 2026-12-29
		# "Remove live-prose and live-config mirror tests from Harness test suite":
		# https://github.com/dmitry-ai/harness/issues/1236
		self.assertTrue(rep_ok['valid'] and 1 == rep_ok['app_rule_count'] and 1 == rep_ok['workspace_rule_count'] and 1 == rep_ok['model_decision_count'])
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		checked = ('scripts/Df/Harness/App/AppAspectPreToolGate.py', 'scripts/Df/Harness/App/AppWriteContentProjector.py', 'scripts/Df/Harness/Gate/PreToolRegistry.py', 'scripts/Df/Harness/Gate/RulesAuditor.py', 'scripts/Df/Harness/Gate/RulesAuditChecker.py')
		for rel in checked:
			self.assertEqual([], AppBoundarySpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
		self.assertTrue(RulesAuditChecker.is_generated_codex_adapter('AGENTS.md', '# Codex: Upwork\n\n<!-- Generated from /p; run harness.py build-native to update. -->\n'))
		self.assertFalse(RulesAuditChecker.is_generated_codex_adapter('GEMINI.md', '# Codex: Upwork\n\n<!-- Generated from /p; run harness.py build-native to update. -->\n'))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t8')
			store = self._seed_magento(root)
			p_evil = '*** Begin Patch\n*** Add File: vendor/third/pkg/Evil.php\n+<?php\n*** End Patch'
			self.assertIsNotNone(AppAspectPreToolGate.check('patch', {'patchText': p_evil}, {'cwd': str(store)}))
			self.assertIsNotNone(AppAspectPreToolGate.check('apply_patch', {'patchText': p_evil}, {'cwd': str(store)}))
			self.assertIsNotNone(AppAspectPreToolGate.check('exec_command', {'cmd': 'echo x >> vendor/third/pkg/B.php', 'workdir': str(store)}, {'cwd': str(root)}))
			self.assertIsNotNone(AppAspectPreToolGate.check('shell', {'cmd': 'rsync -avz . user@host:/html/'}, {'cwd': str(store)}))
			crlf_f = store / 'pub/sample.txt'
			crlf_f.write_bytes(b'a\r\nb\r\nx\r\nd\r\ne\r\n')
			mh = '*** Begin Patch\n*** Update File: pub/sample.txt\n@@\n a\n-b\n+B\n@@\n d\n-e\n+E\n*** End Patch'
			secs = AppWriteContentProjector.extract_patch_sections({'patchText': mh}, store, lambda rel, b: (b / rel).resolve())
			proj_raw, _ = AppWriteContentProjector.compute_content('patch', {'patchText': mh}, str(crlf_f), patch_section=secs[0])
			self.assertEqual('a\nB\nx\nd\nE\n', proj_raw)
			edit_raw, _ = AppWriteContentProjector.compute_content('edit', {'newString': 'a\nB', 'oldString': 'a\nb'}, str(crlf_f))
			self.assertEqual('a\nB\nx\nd\ne\n', edit_raw)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t9')
			store = self._seed_magento(root)
			chk = ForeignVendorPatchCheck()
			mk = lambda tool, args, cwd: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name=tool, repo_root=str(cwd)), tool_args=args)
			for tool, args, cwd in (('shell', {'cmd': 'echo "!/vendor/third/pkg/B.php" | tee -a .gitignore'}, store), ('exec_command', {'cmd': f'git -C "{store.as_posix()}" rm vendor/third/pkg/B.php'}, root), ('bash', {'command': 'sed --in-place=.bak "s/a/b/" vendor/third/pkg/B.php'}, store), ('run_command', {'CommandLine': 'patch -p1 -i /tmp/fix.txt'}, store), ('shell', {'cmd': f'patch -d "{store.as_posix()}" -p1 -i /tmp/fix.txt'}, root)):
				self.assertEqual(1, len(chk.evaluate(mk(tool, args, cwd))), args)
			self.assertEqual((), chk.evaluate(mk('run_command', {'CommandLine': 'patch -p1 -i /tmp/fix.txt'}, store / 'vendor/ngp/core')))
			prim = self._seed_rules_primary(root / 'r')
			# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
			bad_md = '---\ntrigger: model_decision\ndescription: "M"\n---\n<!-- bad -->\n' + ('x' * 17000)
			with patch('Df.Harness.Tdd.Enforcement.Enforcement.git_index_text', return_value=bad_md):
				errs = RulesAuditor.verify_staged(prim, ['apps/magento/rules/20-magento-boundaries.md'], use_index=True)
			self.assertTrue(any(('PER_FILE_BUDGET' in e for e in errs)) and any(('NON_STRIPPED_HTML_COMMENT' in e for e in errs)))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			root = self._tmp_root('t10')
			store = self._seed_magento(root)
			for tool, args in (('bash', {'command': 'echo x >> vendor/third/pkg/B.php'}), ('exec_command', {'cmd': 'rm vendor/third/pkg/B.php'}), ('shell', {'cmd': 'echo "!/vendor/third/pkg/B.php" | tee -a .gitignore'}), ('run_command', {'CommandLine': 'patch -p1 -i /tmp/fix.txt'}), ('exec_command', {'cmd': 'echo x >> B.php', 'workdir': 'vendor/third/pkg'}), ('exec_command', {'CommandLine': '', 'cmd': 'rsync -avz . user@host:/html/'})):
				self.assertIsNotNone(AppAspectPreToolGate.check(tool, args, {'cwd': str(store)}), (tool, args))
			mk = lambda tool, args, cwd: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name=tool, repo_root=str(cwd)), tool_args=args)
			self.assertEqual(1, len(MagentoDeployLockdownCheck().evaluate(mk('exec_command', {'cmd': 'rsync -avz . user@host:/html/'}, store))))
			fv = ForeignVendorPatchCheck()
			self.assertEqual(1, len(fv.evaluate(mk('exec_command', {'cmd': 'echo x >> B.php', 'workdir': 'vendor/third/pkg'}, store))))
			for args, cwd in (({'CommandLine': 'patch -p1 -o vendor/third/pkg/B.php vendor/ngp/core/Ok.php /tmp/fix.txt'}, store), ({'cmd': f'git -C{store.as_posix()} rm vendor/third/pkg/B.php'}, root), ({'cmd': f'patch -d{store.as_posix()} -p1 -i /tmp/fix.txt'}, root), ({'command': 'sed --in-place=.bak -es/a/b/ vendor/third/pkg/B.php'}, store)):
				self.assertEqual(1, len(fv.evaluate(mk('shell', args, cwd))), args)
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		mag_dep = (self._WT / 'apps/magento/rules/21-magento-deploy-lockdown.md').resolve()
		self.assertTrue({'magento-deploy', 'magento-sync'}.issubset(AppRegistry.deploy_subcommands(primary=self._WT)))
		self.assertEqual(((mag_dep,), (mag_dep,), ()), (AppRegistry.deploy_rules_for_subcommand('magento-deploy', primary=self._WT), AppRegistry.deploy_rules_for_subcommand('MAGENTO-SYNC', primary=self._WT), AppRegistry.deploy_rules_for_subcommand('pytest', primary=self._WT)))
		# 2026-12-29
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
		# https://github.com/dmitry-ai/harness/issues/1297
		t11_root = self._tmp_root('t11')
		prim, ws = (t11_root / 'prim', t11_root / 'ws')
		(prim / 'apps/demo/rules').mkdir(parents=True)
		(ws / '\ua616').mkdir(parents=True)
		demo_r = (prim / 'apps/demo/rules/25-demo-deploy.md').resolve()
		demo_r.write_text('---\ntrigger: model_decision\ndescription: "Demo"\n---\n# Demo\n', encoding='utf-8')
		m_doc = {'aspects': [], 'deploy_rules': ['rules/25-demo-deploy.md'], 'deploy_subcommands': ['demo-push'], 'entrypoints': {}, 'id': 'demo', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}
		(prim / 'apps/demo/app.json').write_text(json.dumps(m_doc), encoding='utf-8')
		self.assertEqual((frozenset({'demo-push'}), (demo_r,), ()), (AppRegistry.deploy_subcommands(primary=prim), AppRegistry.deploy_rules_for_subcommand('demo-push', primary=prim), AppRegistry.deploy_rule_files_for_root(ws, primary=prim)))
		(ws / '\ua616/project.json').write_text(json.dumps({'apps': ['demo']}), encoding='utf-8')
		self.assertEqual((demo_r,), AppRegistry.deploy_rule_files_for_root(ws, primary=prim))
		(prim / 'apps/demo/app.json').write_text(json.dumps({**m_doc, 'deploy_rules': ['../../../rules/00-scope.md']}), encoding='utf-8')
		with self.assertRaises(ValueError):
			AppRegistry.deploy_rules_for_subcommand('demo-push', primary=prim)
		for rel in ('scripts/Df/Harness/App/AppManifestCatalog.py', 'scripts/Df/Harness/App/AppRegistry.py'):
			self.assertEqual([], AppBoundarySpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`T41.t10()`
	# @used-by :meth:`T41.t2()`
	# @used-by :meth:`T41.t3()`
	# @used-by :meth:`T41.t4()`
	# @used-by :meth:`T41.t8()`
	# @used-by :meth:`T41.t9()`
	@staticmethod
	def _seed_magento(root: Path) -> Path:
		store = root / 'store'
		for d in (root / '\ua616/apps/magento', store / 'app/etc', store / 'pub', store / 'vendor/ngp/core', store / 'vendor/mage2pro/core', store / 'vendor/third/pkg'):
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'mage2pro/core': {'scope': 'shared'}, 'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}), encoding='utf-8')
		(root / '\ua616/paths.json').write_text(json.dumps({'paths': {'client_code_dir': store.as_posix()}, 'version': 1}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		(store / '.gitignore').write_text('*\n!*/\n!/vendor/legacy/kept.php\n', encoding='utf-8', newline='\n')
		return store
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`T41.t5()`
	# @used-by :meth:`T41.t6()`
	# @used-by :meth:`T41.t9()`
	@staticmethod
	def _seed_rules_primary(base: Path) -> Path:
		prim = base / 'prim'
		for d in (prim / 'rules', prim / 'apps/magento/rules', prim / 'skills'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\ndescription: "Scope"\n---\n# Scope\nAlways on rule.\n', encoding='utf-8', newline='\n')
		(prim / 'apps/magento/app.json').write_text(json.dumps({'aspects': [], 'entrypoints': {}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		(prim / 'apps/magento/rules/20-magento-boundaries.md').write_text('---\ntrigger: model_decision\ndescription: "Magento boundaries"\n---\n# Magento\nOn demand.\n', encoding='utf-8', newline='\n')
		return prim
	# 2026-12-29
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T41":
	# https://github.com/dmitry-ai/harness/issues/1297
	# @used-by :meth:`T41.t10()`
	# @used-by :meth:`T41.t11()`
	# @used-by :meth:`T41.t2()`
	# @used-by :meth:`T41.t3()`
	# @used-by :meth:`T41.t4()`
	# @used-by :meth:`T41.t5()`
	# @used-by :meth:`T41.t6()`
	# @used-by :meth:`T41.t8()`
	# @used-by :meth:`T41.t9()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root