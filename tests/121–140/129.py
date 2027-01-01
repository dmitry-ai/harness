# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock, patch
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Deploy.DeployGoalVector import DeployGoalVector
from Df.Apps.Magento.Deploy.MagentoDbPrivilegePreflight import MagentoDbPrivilegePreflight
from Df.Apps.Magento.Deploy.MagentoDeployPlanBuilder import MagentoDeployPlanBuilder
from Df.Harness.Arch.ArchReportContract import ARCH_FINDING_CLASSES
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
from Df.Harness.Arch.ReviewValidator import ReviewValidator
from Df.Harness.Config.ProjectionPublisher import ProjectionPublisher
from Df.Harness.Deploy.PayloadWorkspace import PayloadWorkspace
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Git.LandingLease import LandingLease
# 2026-12-29
# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
# https://github.com/dmitry-ai/harness/issues/1271
from Df.Harness.Git.LandingQueue import LandingQueue
from Df.Harness.Git.LandingTicket import LandingTicket
from Df.Harness.Grounding.Tier0Index import Tier0Index
from Df.Harness.Tdd.DiffExecutability import DiffExecutability
from Df.Harness.Tdd.Exemption import Exemption
from Df.Harness.Tdd.MagentoDiffClassifier import MagentoDiffClassifier
from Df.Harness.Tdd.SubstantiveTestChecker import SubstantiveTestChecker
from Df.Harness.Tdd.TestMeaningfulnessSpecification import TestMeaningfulnessSpecification
from git_fixture_cache import FakeClock
from types import SimpleNamespace
import agent_tools.issue_lifecycle
import os
import tempfile
import unittest
# 2026-12-29
# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
# https://github.com/dmitry-ai/harness/issues/1230
class T129(unittest.TestCase):
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		g_all = DeployGoalVector(composer=True, composer_packages=('ngp/core',), di=True, maintenance=True, static=True, upgrade=True)
		sc = MagentoDeployPlanBuilder.build(env, g_all, uploads={'vendor/ngp/core/composer.json': b'{}'}, deletes=(), overlay_bytes={}, run_id='a1a', topology=topo)['script']
		self.assertIn('_df_phase setup_upgrade 1 0', sc)
		self.assertNotIn('_df_phase setup_upgrade 1 1', sc)
		self.assertIn('_df_db_pre=', sc)
		self.assertIn('_df_db_post=', sc)
		self.assertIn('_df_phase di_compile 1 0', sc)
		self.assertIn('gen_bak/code', sc)
		self.assertIn('_DF_HAS_GEN_SNAP=1', sc)
		self.assertIn('_df_restore_gen_snap', sc)
		self.assertIn('_df_phase pre_open_gate 1 0', sc)
		self.assertNotIn('_df_phase pre_open_gate 1 1', sc)
	# 2026-12-29
	# "Make MagentoDeployPlanBuilder rollback-safe for generated/ and pre-DB-mutation setup:upgrade failures":
	# https://github.com/dmitry-ai/harness/issues/1230
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		topo = ThemeTopologyResolver.resolve()
		env = {'confinement_prefix': '/srv/app', 'critical_assets': [], 'extra': {}, 'lock_wait_seconds': 300, 'name': 'production', 'opcache_reset_cmd': 'cachetool opcache:reset', 'root_dir': '/srv/app/html'}
		sc = MagentoDeployPlanBuilder.build(env, DeployGoalVector(di=True, maintenance=True), uploads={'app/code/A/B/X.php': b'<?php\n'}, deletes=(), overlay_bytes={}, run_id='a1b', topology=topo)['script']
		self.assertIn('_df_restore_gen_snap', sc)
		self.assertIn('elif [ 1 -eq "$_DF_HAS_GEN_SNAP" ] && [ 0 -eq "$_DF_IRREV" ];', sc)
		upg = DeployGoalVector(upgrade=True)
		nex = "GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, CREATE TEMPORARY TABLES, LOCK TABLES, EXECUTE, CREATE VIEW, SHOW VIEW, TRIGGER ON `ngp_db`.* TO 'u'@'localhost'"
		errs = MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': (nex,), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg)
		self.assertTrue(1 == len(errs) and 'shared-hosting DbValidator routine-only gate' in errs[0])
		core_miss = MagentoDbPrivilegePreflight.missing_upgrade_privileges({'db_checked': True, 'db_grants': ("GRANT SELECT ON `ngp_db`.* TO 'u'@'localhost'",), 'db_name': 'ngp_db', 'db_temp_table_ok': True}, upg)
		self.assertTrue(1 == len(core_miss) and 'shared-hosting DbValidator routine-only gate' not in core_miss[0])
	# 2026-12-29
	# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
	# https://github.com/dmitry-ai/harness/issues/1231
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		fake_proc = MagicMock(stdin=MagicMock(), stdout=MagicMock(), stderr=MagicMock())
		fake_proc.wait.return_value = 0
		with patch('subprocess.Popen', return_value=fake_proc), patch.object(SshPosixTransport, '_SshPosixTransport__start_stream_io', side_effect=RuntimeError('thread boom')):
			with self.assertRaises(RuntimeError):
				SshPosixTransport._SshPosixTransport__default_stream_runner(['ssh'], input_bytes=b'x', on_chunk=lambda _b: None)
		self.assertTrue(fake_proc.kill.called and fake_proc.wait.called and fake_proc.stdin.close.called and fake_proc.stdout.close.called and fake_proc.stderr.close.called)
		with tempfile.TemporaryDirectory() as td:
			out = Path(td) / 'partial.bin'
			# @used-by :meth:`T129.t3()`
			def _boom(_a, *, on_chunk, **_kw):
				on_chunk(b'partial')
				raise RuntimeError('mid-stream crash')
			with self.assertRaises(RuntimeError):
				SshPosixTransport(ssh_exe=Path('ssh'), stream_runner_fn=_boom).stream_script_to_file('u@h', 'echo hi', out)
			self.assertFalse(out.exists())
	# 2026-12-29
	# "Enforce try..finally RAII cleanup in SshPosixTransport and atomic writes in PayloadWorkspace":
	# https://github.com/dmitry-ai/harness/issues/1231
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, seen = (Path(td).resolve(), [])
			orig = __import__('Df.Harness.Deploy.PayloadWorkspace', fromlist=['replace_bytes']).replace_bytes
			with patch('Df.Harness.Deploy.PayloadWorkspace.replace_bytes', side_effect=lambda p, b: (seen.append(Path(p).name) or orig(p, b))):
				pdir = PayloadWorkspace.stage_files(root / 'st', {'app/a.php': b'<?php\n'})
				ws = PayloadWorkspace.load(root, pdir)
				ws.save_rollback_blob('r1', 'app/a.php', b'<?php old\n', existed=True)
				ws.build_rollback_payload('r1', root / 'rb')
			self.assertEqual(2, seen.count('a.php'))
	# 2026-12-29
	# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1232
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		bad_open = "def leak(p):\n\tfh = open(p, 'r')\n\treturn fh.read()\n"
		ok_with = "def safe(p):\n\twith open(p, 'r') as fh:\n\t\treturn fh.read()\n"
		ok_fin = "def safe2(p):\n\tfh = open(p, 'r')\n\ttry:\n\t\treturn fh.read()\n\tfinally:\n\t\tfh.close()\n"
		bad_m = "def d():\n\treturn 'php bin/magento maintenance:enable'\n"
		ok_m = "def d():\n\treturn 'trap cleanup EXIT; php bin/magento maintenance:enable; php bin/magento maintenance:disable'\n"
		self.assertTrue(any(('ATOMICITY_UNGUARDED_RESOURCE' in e for e in ResourceAtomicitySpecification.check_source('a.py', bad_open))))
		self.assertEqual([], ResourceAtomicitySpecification.check_source('a.py', ok_with))
		self.assertEqual([], ResourceAtomicitySpecification.check_source('a.py', ok_fin))
		self.assertTrue(any(('ATOMICITY_MAINTENANCE_NO_TRAP' in e for e in ResourceAtomicitySpecification.check_source('b.py', bad_m))))
		self.assertEqual([], ResourceAtomicitySpecification.check_source('b.py', ok_m))
	# 2026-12-29
	# "Enforce operational atomicity and resource-leak rejection in Tier-0 preflight and arch-auditor":
	# https://github.com/dmitry-ai/harness/issues/1232
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertIn('atomicity_or_resource_leak', ARCH_FINDING_CLASSES)
		self.assertIn('arch-2:atomicity_or_resource_leak', ReviewValidator.CANONICAL_RULE_IDS)
		v_ok = {'findings': [{'description': 'Missing try..finally leaves maintenance on', 'id': 'F1', 'rule_id': 'arch-2:atomicity_or_resource_leak', 'severity': 'critical', 'status': 'open', 'symbol': 'run', 'target': 'a.py', 'violation_class': 'atomicity_or_resource_leak'}], 'package': 'p.json', 'package_sha256': 'x', 'pattern_checks': [{'category': 'Behavioral', 'evidence': 'ok', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Memento'}], 'result': 'needs_changes', 'review_mode': 'falsifier', 'schema_version': 1, 'summary': 'blocked'}
		self.assertEqual([], ReviewValidator().validate(v_ok, package_rel='p.json', package_sha256='x'))
		self.assertTrue(bool(ReviewValidator().validate({**v_ok, 'result': 'approved'}, package_rel='p.json', package_sha256='x')))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'bad.py').write_text("import sqlite3\ndef f():\n\tc = sqlite3.connect(':memory:')\n\treturn c.execute('SELECT 1').fetchall()\n", encoding='utf-8')
			res = PrePrepareStaticGate.check('code_diff', repo=repo, target_rels=('bad.py',))
			self.assertTrue((not res['valid']) and any(('ATOMICITY_UNGUARDED_RESOURCE' in e for e in res['violations'])))
	# 2026-12-29
	# "Derive Magento DB preflight privileges from target DbValidator.php":
	# https://github.com/dmitry-ai/harness/issues/1233
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		patched = b"$requiredPrivileges = [\n 'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'CREATE', 'DROP', 'INDEX', 'ALTER',\n 'CREATE TEMPORARY TABLES', 'LOCK TABLES', 'EXECUTE', 'CREATE VIEW', 'SHOW VIEW',\n # 'CREATE ROUTINE',\n // 'ALTER ROUTINE',\n 'TRIGGER'\n];\n"
		upg = DeployGoalVector(upgrade=True)
		nex = "GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, CREATE TEMPORARY TABLES, LOCK TABLES, EXECUTE, CREATE VIEW, SHOW VIEW, TRIGGER ON `ngp_db`.* TO 'u'@'localhost'"
		pf = {'db_checked': True, 'db_grants': (nex,), 'db_name': 'ngp_db', 'db_temp_table_ok': True, 'files': {}}
		self.assertEqual(14, len(MagentoDbPrivilegePreflight.extract_required_privileges(patched) or ()))
		self.assertEqual([], MagentoDbPrivilegePreflight.missing_upgrade_privileges({**pf, 'files': {MagentoDbPrivilegePreflight.DB_VALIDATOR_REL: patched}}, upg))
		self.assertEqual([], MagentoDbPrivilegePreflight.missing_upgrade_privileges(pf, upg, staged_files={MagentoDbPrivilegePreflight.DB_VALIDATOR_REL: patched}))
		self.assertTrue(bool(MagentoDbPrivilegePreflight.missing_upgrade_privileges({**pf, 'files': {MagentoDbPrivilegePreflight.DB_VALIDATOR_REL: patched}}, upg, staged_files={MagentoDbPrivilegePreflight.DB_VALIDATOR_REL: b'<?php $requiredPrivileges = self::PRIVS;'})))
		self.assertTrue(bool(MagentoDbPrivilegePreflight.missing_upgrade_privileges(pf, upg)))
		self.assertIn(MagentoDbPrivilegePreflight.DB_VALIDATOR_REL, MagentoDbPrivilegePreflight.PREFLIGHT_PHP)
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		patch_php = '<?php namespace NGP\\Core\\Setup\\Patch\\Data; use Magento\\Framework\\Setup\\Patch\\DataPatchInterface; class Fix implements DataPatchInterface { function apply() {} }\n'
		self.assertEqual('one_shot_data_patch', MagentoDiffClassifier.classify('Setup/Patch/Data/Fix.php', (None, patch_php), Path.cwd()))
		self.assertIn('one_shot_data_patch', DiffExecutability.NON_EXECUTABLE_CATEGORIES)
		self.assertIsNone(MagentoDiffClassifier.classify('Model/Regular.php', (None, '<?php class Regular {}\n'), Path.cwd()))
		php_dp = '<?php use NGP\\Core\\Setup\\Patch\\Data\\Fix; class FixTest { function t01() { self::assertTrue(true); } }\n'
		php_lint = '<?php class CTest { private function readModFile($r){ return file_get_contents(__DIR__."/$r"); } function t01(){ self::assertMatchesRegularExpression("/use/", $this->readModFile("a.php")); } }\n'
		js_lint = 'const files = fs.readdirSync(__dirname).filter(f => f.endsWith(".js")); for (const f of files) { const s = fs.readFileSync(path.join(__dirname, f), "utf8"); assert.ok(360 >= s.split("\\n").length); }\n'
		py_mock = 'def t1(self):\n\twith ' + ', '.join((f'patch("m.f{i}")' for i in range(10))) + ':\n\t\tself.assertTrue(True)\n'
		py_priv = 'def t2(self):\n\twith patch.object(TurnAuditor, "_TurnAuditor__check_x"):\n\t\tself.assertTrue(True)\n'
		py_cfg = 'def t3(self):\n\td = json.loads((HARNESS_CODE / "paths.json").read_text())\n\tself.assertIn("x", d)\n'
		self.assertTrue(any(('ONE_SHOT_DATA_PATCH_TEST' in e for e in TestMeaningfulnessSpecification.check_content('FixTest.php', php_dp))))
		self.assertTrue(any(('SOURCE_TEXT_LINTER_TEST' in e for e in TestMeaningfulnessSpecification.check_content('CTest.php', php_lint))))
		self.assertTrue(any(('SOURCE_TEXT_LINTER_TEST' in e for e in TestMeaningfulnessSpecification.check_content('a.test.js', js_lint))))
		self.assertTrue(any(('MOCK_THEATER_EXCESSIVE_PATCHES' in e for e in TestMeaningfulnessSpecification.check_content('t.py', py_mock))))
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in TestMeaningfulnessSpecification.check_content('t.py', py_priv))))
		self.assertTrue(any(('LIVE_CONFIG_READ_IN_TEST' in e for e in TestMeaningfulnessSpecification.check_content('t.py', py_cfg))))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('t.py', 'def t1(self):\n\tself.assertEqual(2, add(1, 1))\n'))
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		php_dp = '<?php use NGP\\Core\\Setup\\Patch\\Data\\Fix; class FixTest { function t01() { self::assertTrue(true); } }\n'
		self.assertTrue(any(('ONE_SHOT_DATA_PATCH_TEST' in e for e in SubstantiveTestChecker.source_text_assertion_issues('FixTest.php', php_dp.splitlines(), full_content=php_dp))))
		self.assertIn('meaningless_or_harmful_test', ARCH_FINDING_CLASSES)
		self.assertIn('arch-2:meaningless_or_harmful_test', ReviewValidator.CANONICAL_RULE_IDS)
		v_bad = {'findings': [{'description': 'Fake-SQL one-shot DataPatch test', 'id': 'F1', 'rule_id': 'arch-2:meaningless_or_harmful_test', 'severity': 'significant', 'status': 'open', 'symbol': 't01', 'target': 'FixTest.php', 'violation_class': 'meaningless_or_harmful_test'}], 'package': 'p.json', 'package_sha256': 'x', 'pattern_checks': [{'category': 'Behavioral', 'evidence': 'ok', 'outcome': 'grounded', 'overengineering_risk': 'low', 'participants_verified': True, 'pattern': 'Specification'}], 'result': 'needs_changes', 'review_mode': 'falsifier', 'schema_version': 1, 'summary': 'blocked'}
		self.assertEqual([], ReviewValidator().validate(v_bad, package_rel='p.json', package_sha256='x'))
		self.assertTrue(bool(ReviewValidator().validate({**v_bad, 'result': 'approved'}, package_rel='p.json', package_sha256='x')))
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		patch_php = '<?php namespace NGP\\Core\\Setup\\Patch\\Data; class Fix implements DataPatchInterface {}\n'
		self.assertIsNone(MagentoDiffClassifier.classify('Test/Unit/Setup/Patch/Data/FixTest.php', (None, patch_php), Path.cwd()))
		py_qual = 'def t1(self):\n\twith unittest.mock.patch.object(C, "_C__priv"):\n\t\tpass\n'
		py_http = 'def t2(self):\n\t' + '\n\t'.join((f'client.patch("/u/{i}")' for i in range(12))) + '\n'
		py_2ln = 'def t3(self):\n\tp = HARNESS_CODE / "paths.json"\n\tx = p.read_text()\n'
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in TestMeaningfulnessSpecification.check_content('t.py', py_qual))))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('t.py', py_http))
		self.assertTrue(any(('LIVE_CONFIG_READ_IN_TEST' in e for e in TestMeaningfulnessSpecification.check_content('t.py', py_2ln))))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('GTest.php', '<?php $h = file_get_contents(__DIR__."/data/sample.html"); self::assertStringContainsString("index.php", $h);\n'))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('g.test.js', 'const files = fs.readdirSync(__dirname).filter(f => f.endsWith(".json")); const h = fs.readFileSync(path.join(__dirname, files[0]), "utf8"); assert.ok(h.includes("ok"));\n'))
		py_dec = '@unittest.mock.patch.object(C, "_C__priv")\ndef t4(self):\n\tp = HARNESS_CODE / "paths.json"\n\tq = p\n\treturn q.read_text()\n'
		dec_errs = TestMeaningfulnessSpecification.check_content('t.py', py_dec, added_line_numbers={1})
		self.assertTrue(any(('PRIVATE_SUT_MANGLING_TEST' in e for e in dec_errs)) and any(('LIVE_CONFIG_READ_IN_TEST' in e for e in dec_errs)))
		js_mix = 'const fixture = 1;\nconst s = fs.readFileSync(path.join(__dirname, "launcher.js"), "utf8"); assert.ok(s.includes("x"));\n'
		self.assertTrue(any(('SOURCE_TEXT_LINTER_TEST' in e for e in TestMeaningfulnessSpecification.check_content('a.test.js', js_mix))))
		self.assertTrue(any(('SOURCE_TEXT_LINTER_TEST' in e for e in SubstantiveTestChecker.source_text_assertion_issues('a.test.js', [js_mix], full_content=None, added_line_numbers={50}))))
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		patch_php = '<?php namespace NGP\\Core\\Setup\\Patch\\Data; class Fix implements DataPatchInterface {}\n'
		with tempfile.TemporaryDirectory() as td:
			dp = Path(td) / 'Setup/Patch/Data/Fix.php'
			dp.parent.mkdir(parents=True, exist_ok=True)
			dp.write_text(patch_php, encoding='utf-8')
			gate = MagicMock(root=Path(td))
			with patch.object(agent_tools.issue_lifecycle, 'origin_repo_slug', return_value='national-glass-partitions/core'), patch.object(DiffExecutability, 'classify_git_path', return_value='one_shot_data_patch'):
				with self.assertRaises(ValueError):
					Exemption.verify_staged_issue_urls(gate, ['Setup/Patch/Data/Fix.php'], 'https://github.com/national-glass-partitions/core/issues/99')
	# 2026-12-29
	# "Enforce rollback and atomic commit safety in ProjectionPublisher, LandingLease, and Tier0Index":
	# https://github.com/dmitry-ai/harness/issues/1237
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		import Df.Harness.Config.ProjectionPublisher as pp_mod
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			f1, f2 = (root / 'a.md', root / 'b.md')
			self.assertTrue(ProjectionPublisher(root, {f1: 'v1'}).run()['valid'])
			calls = []
			orig = pp_mod.dfh_replace_bytes
			# @used-by :meth:`T129.t12()`
			def _fail_second(path: Path, data: bytes) -> None:
				calls.append(path)
				if path == f2:
					raise OSError('disk full')
				orig(path, data)
			with patch.object(pp_mod, 'dfh_replace_bytes', side_effect=_fail_second):
				with self.assertRaises(OSError):
					ProjectionPublisher(root, {f1: 'v2', f2: 'new'}).run()
			self.assertEqual('v1', f1.read_text(encoding='utf-8'))
			self.assertFalse(f2.exists())
	# 2026-12-29
	# "Enforce rollback and atomic commit safety in ProjectionPublisher, LandingLease, and Tier0Index":
	# https://github.com/dmitry-ai/harness/issues/1237
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		import Df.Harness.Git.LandingLease as ll_mod
		import Df.Harness.Grounding.Tier0Index as ti_mod
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / 'ꘖ/data').mkdir(parents=True)
			h1, h2 = (LandingLease(root, owner='w1'), LandingLease(root, owner='w2'))
			self.assertTrue(h1.acquire(wait=False)['acquired'])
			with patch.object(ll_mod.time, 'sleep', side_effect=KeyboardInterrupt):
				with self.assertRaises(KeyboardInterrupt):
					h2.acquire(wait=True, timeout=5.0)
			self.assertEqual([], h2.status()['queue'])
			h1.release()
			idx = Tier0Index(root)
			idx.entries = {'a.md': {'sha256': 'x'}}
			with patch.object(ti_mod, 'dfh_replace_bytes', wraps=ti_mod.dfh_replace_bytes) as rep:
				idx.load_index([])
				idx.sync_ledger()
				self.assertGreaterEqual(rep.call_count, 2)
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, clk = (Path(td).resolve(), FakeClock(1_700_000_000.0))
			(root / 'ꘖ/data').mkdir(parents=True)
			l1, h1 = (LandingLease(root, owner='w1', clock=clk), LandingLease(root, owner='h1', clock=clk))
			with l1.hold(timeout=5.0, ttl=60.0, poll_interval=0.1) as outer:
				self.assertTrue(outer['acquired'] and (not outer.get('reentrant')) and 0 == outer['queue_epoch'])
				with l1.hold(timeout=0.1, ttl=60.0, poll_interval=0.1) as inner:
					self.assertTrue(inner['acquired'] and inner['reentrant'])
				clk.advance(50.0)
				self.assertTrue(l1.renew(ttl=60.0))
				clk.advance(50.0)
				self.assertFalse(LandingLease(root, owner='w2', clock=clk).acquire(wait=False)['acquired'])
				LandingLease(root, owner='w2', clock=clk).release()
			self.assertTrue(l1.status()['free'] and 1 == l1.status()['queue_epoch'])
			self.assertTrue(h1.acquire(wait=False, ttl=60.0)['acquired'])
			w_clk = SimpleNamespace(monotonic=clk.monotonic, sleep=lambda s: (clk.sleep(s), h1.release() if 2 == len(clk.sleeps) else None), time=clk.time)
			got = LandingLease(root, owner='w3', clock=w_clk).acquire(wait=True, timeout=0.5, ttl=60.0, poll_interval=0.2)
			self.assertTrue(got['acquired'] and 2 == got['queue_epoch'])
			LandingLease(root, owner='w3', clock=clk).release()
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, clk = (Path(td).resolve(), FakeClock(1_700_000_100.0))
			(root / 'ꘖ/data').mkdir(parents=True)
			q, opts = (LandingQueue(root, clock=clk), {'no_tests_reason': None, 'promote_snapshot': True, 'push': True, 'remove': True, 'run_tests': True, 'tag': True, 'target_branch': 'main'})
			t1 = q.enqueue({'actor_conversation_id': 'a1', 'branch': 'task/b1', 'conversation_id': 'c1', 'head_sha': '1' * 40, 'options': opts, 'owner': 'o1', 'pid': os.getpid(), 'platform': 'antigravity', 'turn_key': 'tk1', 'worktree_path': str(root / 'wt1')})
			t1_dup = q.enqueue({'branch': 'task/b1', 'head_sha': '1' * 40, 'options': opts, 'owner': 'o1', 'pid': os.getpid(), 'worktree_path': str(root / 'wt1')})
			clk.advance(0.01)
			t2 = q.enqueue({'branch': 'task/b2', 'head_sha': '2' * 40, 'options': {**opts, 'no_tests_reason': 'verified-out-of-band-for-compat-split'}, 'owner': 'o2', 'pid': os.getpid(), 'worktree_path': str(root / 'wt2')})
			self.assertTrue(t1.ticket_id == t1_dup.ticket_id and t1.options_key() != t2.options_key() and [t1.ticket_id, t2.ticket_id] == [x.ticket_id for x in q.list_queued()])
			self.assertEqual((1, 2), (q.position_of(t1.ticket_id), q.position_of(t2.ticket_id)))
			waited, timed_out = q.wait_ticket(t2.ticket_id, timeout=0.3, poll_interval=0.1)
			self.assertTrue(timed_out and None is not waited and 'queued' == waited.status and 2 == q.position_of(t2.ticket_id))
			claimed = q.claim_batch([t1.ticket_id], leader_pid=os.getpid())
			done = q.complete_ticket(t1.ticket_id, 'landed', result={'head': '1' * 40, 'landed': True, 'valid': True})
			fin, to2 = q.wait_ticket(t1.ticket_id, timeout=0.1, poll_interval=0.05)
			self.assertTrue(1 == len(claimed) and 'running' == claimed[0].status and None is not done and done.is_terminal() and (not to2) and None is not fin and ('c1', 'antigravity', 'tk1') == (fin.conversation_id, fin.platform, fin.turn_key))
			self.assertEqual(t1.to_dict(), LandingTicket.from_dict(t1.to_dict()).to_dict())
	# 2026-12-29
	# "Persist resumable FIFO landing tickets with LandingLease heartbeat":
	# https://github.com/dmitry-ai/harness/issues/1271
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, clk = (Path(td).resolve(), FakeClock(1_700_000_200.0))
			(root / 'ꘖ/data').mkdir(parents=True)
			anc_shas = {'a' * 40}
			q = LandingQueue(root, clock=clk, git_read_fn=lambda args: SimpleNamespace(returncode=0 if (3 <= len(args) and 'merge-base' == args[0] and args[2] in anc_shas) else 1, stdout=b''))
			ta = q.enqueue({'branch': 'task/a', 'head_sha': 'a' * 40, 'options': {'target_branch': 'main'}, 'owner': 'oa', 'pid': os.getpid(), 'worktree_path': str(root / 'wta')})
			clk.advance(0.01)
			tb = q.enqueue({'branch': 'task/b', 'head_sha': 'b' * 40, 'options': {'target_branch': 'main'}, 'owner': 'ob', 'pid': os.getpid(), 'worktree_path': str(root / 'wtb')})
			clk.advance(0.01)
			tc = q.enqueue({'branch': 'task/c', 'head_sha': 'c' * 40, 'options': {'target_branch': 'main'}, 'owner': 'oc', 'pid': os.getpid(), 'worktree_path': str(root / 'wtc')})
			q.claim_batch([ta.ticket_id, tb.ticket_id], leader_pid=999999)
			with patch('Df.Harness.Git.LandingQueue.dfh_pid_is_alive', side_effect=lambda p: p == os.getpid()):
				rec = q.reconcile_running()
			ga, gb = (q.get_ticket(ta.ticket_id), q.get_ticket(tb.ticket_id))
			self.assertTrue(2 == len(rec) and None is not ga and 'landed' == ga.status and None is not gb and 'queued' == gb.status and None is gb.leader_pid)
			self.assertEqual([tb.ticket_id, tc.ticket_id], [x.ticket_id for x in q.list_queued()])
	# 2027-01-01
	# "Reject newly added import-time side effects in Python test modules":
	# https://github.com/dmitry-ai/harness/issues/1634
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		bad_mod = 'X = 1\n_TMP = tempfile.mkdtemp()\n'
		bad_cls = "class T1:\n\t_WARM = (ReviewStore.prepare_package('a'), Path('x').write_text('y'))\n"
		bad_io = "open('a.txt', 'w')\nos.makedirs('d')\ndfh_replace_bytes(p, b'x')\n"
		ok_fn = "class T1:\n\tdef setUpClass(cls):\n\t\tcls._d = tempfile.mkdtemp()\n"
		for src in (bad_mod, bad_cls, bad_io):
			errs = TestMeaningfulnessSpecification.check_content('99.py', src)
			self.assertTrue(any(('IMPORT_TIME_SIDE_EFFECT_IN_TEST' in e for e in errs)), src)
		self.assertEqual(2, len(TestMeaningfulnessSpecification.check_content('99.py', bad_cls)))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('99.py', bad_mod, added_line_numbers={1}))
		self.assertTrue(any(('IMPORT_TIME_SIDE_EFFECT_IN_TEST' in e for e in TestMeaningfulnessSpecification.check_content('99.py', bad_mod, added_line_numbers={2}))))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('99.py', ok_fn))
		self.assertEqual([], TestMeaningfulnessSpecification.check_content('99.py', '_ROOT = Path(__file__).resolve()\n'))
if '__main__' == __name__:
	unittest.main()
