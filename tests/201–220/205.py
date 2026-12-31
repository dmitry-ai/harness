# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-31
# "Route atomicity targets and 0x00 blobs universally in StagedGates":
# https://github.com/dmitry-ai/harness/issues/1476
from unittest.mock import patch
from Df.Harness.Arch.PolyglotAtomicitySpecification import PolyglotAtomicitySpecification
from Df.Harness.Arch.PythonAtomicitySpecification import PythonAtomicitySpecification
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.CodeOperationalAtomicityCheck import CodeOperationalAtomicityCheck
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
# 2026-12-31
# "Route atomicity targets and 0x00 blobs universally in StagedGates":
# https://github.com/dmitry-ai/harness/issues/1476
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.StagedGates import StagedGates
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
class T205(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t205_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad = '\n'.join(('def leak(p):', '\ttry:', '\t\tx = 1', '\tfinally:', '\t\tx = 2', "\tfh = open(p, 'r')", '\treturn x'))
		ok_sib = '\n'.join(('def safe(p):', "\tfh = open(p, 'r')", '\ttry:', '\t\treturn fh.read()', '\tfinally:', '\t\tfh.close()'))
		ok_opt = '\n'.join(('def opt(p):', "\tfh = open(p, 'r')  # ATOMICITY-OK: caller owns", '\treturn fh'))
		self.assertTrue(any(('ATOMICITY_UNGUARDED_RESOURCE' in e for e in PythonAtomicitySpecification.check_source('a.py', bad))))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', ok_sib))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', ok_opt))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		bad_sql = '\n'.join(('def db(p):', '\twith sqlite3.connect(p) as c:', '\t\tc.execute("SELECT 1")'))
		ok_sql = '\n'.join(('def db(p):', '\twith contextlib.closing(sqlite3.connect(p)) as c:', '\t\tc.execute("SELECT 1")'))
		bad_pop = '\n'.join(('def run(cmd):', '\twith subprocess.Popen(cmd) as pr:', '\t\tpr.wait()'))
		ok_pop = '\n'.join(('def run(cmd):', '\tpr = subprocess.Popen(cmd)', '\ttry:', '\t\tpr.wait()', '\tfinally:', '\t\tpr.kill()'))
		self.assertTrue(any(('ATOMICITY_BARE_SQLITE_WITH' in e for e in PythonAtomicitySpecification.check_source('a.py', bad_sql))))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', ok_sql))
		self.assertTrue(any(('ATOMICITY_BARE_POPEN_WITH' in e for e in PythonAtomicitySpecification.check_source('a.py', bad_pop))))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', ok_pop))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		w_txt = '\n'.join(('def save(p):', "\tp.write_text('x', encoding='utf-8')"))
		w_open = '\n'.join(('def save(p):', "\twith open(p, 'w') as fh:", "\t\tfh.write('x')"))
		bad_rep = '\n'.join(('def swap(a, b):', '\tos.replace(a, b)'))
		ok_rep = '\n'.join(('def swap(fd, a, b):', '\tos.fsync(fd)', '\tos.replace(a, b)'))
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in e for e in PythonAtomicitySpecification.check_source('a.py', w_txt))))
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in e for e in PythonAtomicitySpecification.check_source('a.py', w_open))))
		self.assertTrue(any(('ATOMICITY_UNFSYNCED_REPLACE' in e for e in PythonAtomicitySpecification.check_source('a.py', bad_rep))))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', ok_rep))
		self.assertEqual([], PythonAtomicitySpecification.check_source('scripts/Df/Harness/Config/AtomicWriter.py', bad_rep))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		js_bad = "fs.writeFileSync(p, 'x')"
		js_sync = "writeFileAtomic(p, 'x', { sync: false })"
		js_ren = 'fs.renameSync(tmp, dst)'
		js_ok = '\n'.join(('fs.fsyncSync(fd)', 'fs.renameSync(tmp, dst)'))
		php_bad = "file_put_contents($p, 'x')"
		ps_bad = "Set-Content -Path $p -Value 'x'"
		cs_bad = 'File.WriteAllText(p, "x")'
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in e for e in PolyglotAtomicitySpecification.check_source('a.mjs', js_bad))))
		self.assertTrue(any(('ATOMICITY_UNFSYNCED_REPLACE' in e for e in PolyglotAtomicitySpecification.check_source('a.mjs', js_sync))))
		self.assertTrue(any(('ATOMICITY_UNFSYNCED_REPLACE' in e for e in PolyglotAtomicitySpecification.check_source('a.mjs', js_ren))))
		self.assertEqual([], PolyglotAtomicitySpecification.check_source('a.mjs', js_ok))
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in e for e in PolyglotAtomicitySpecification.check_source('a.php', php_bad))))
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in e for e in PolyglotAtomicitySpecification.check_source('a.ps1', ps_bad))))
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in e for e in PolyglotAtomicitySpecification.check_source('a.cs', cs_bad))))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertTrue(any(('ATOMICITY_NUL_BYTE_CORRUPTION' in e for e in PolyglotAtomicitySpecification.check_raw_bytes('cfg.json', b'\x00\x00'))))
		self.assertEqual([], PolyglotAtomicitySpecification.check_raw_bytes('cfg.json', b'{"ok":true}\n'))
		self.assertTrue(any(('ATOMICITY_TRACKED_RUNTIME_STATE' in e for e in PolyglotAtomicitySpecification.check_tracked_path('state/app.lock'))))
		self.assertTrue(any(('ATOMICITY_TRACKED_RUNTIME_STATE' in e for e in PolyglotAtomicitySpecification.check_tracked_path('data/active-turn.json'))))
		self.assertEqual([], PolyglotAtomicitySpecification.check_tracked_path('tests/fixtures/sample.lock'))
		self.assertEqual([], PolyglotAtomicitySpecification.check_source('a.mjs', "fs.writeFileSync(p, 'x') // ATOMICITY-OK: fixture"))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		self.assertIn('code.operational_atomicity', AspectCatalog.GIT_STAGED_ASPECT_IDS)
		chk = CodeOperationalAtomicityCheck()
		bad = '\n'.join(('def f(p):', "\tp.write_text('x', encoding='utf-8')"))
		c_new = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(path='mod.py', surface='code_file'), raw_text=bad, baseline_text='')
		c_old = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(path='mod.py', surface='code_file'), raw_text=bad, baseline_text=bad)
		c_nul = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(path='cfg.json', surface='any'), raw_text='', extra={'raw_bytes': b'\x00'})
		self.assertTrue(bool(chk.evaluate(c_new)))
		self.assertEqual((), chk.evaluate(c_old))
		self.assertTrue(any(('ATOMICITY_NUL_BYTE_CORRUPTION' in v.message for v in chk.evaluate(c_nul))))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		d = self._TMP / 't7'
		d.mkdir(parents=True, exist_ok=True)
		py_f = d / 'mod.py'
		py_f.write_text('\n'.join(('def f(p, b):', "\tp.write_text('x', encoding='utf-8')", '\tos.replace(p, b)')) + '\n', encoding='utf-8', newline='\n')
		surf = ResourceAtomicitySpecification.extract_mutation_surface(d, ('mod.py',))
		kinds = {item['kind'] for item in surf}
		self.assertTrue({'file_write', 'file_replace'} <= kinds and 2 <= len(surf))
		rep = ResourceAtomicitySpecification.audit_files(d, ('mod.py',))
		self.assertTrue((not rep['valid']) and 2 <= len(rep['violations']))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		path_rep = '\n'.join(('def swap(a, b):', '\ta.replace(b)'))
		df_ren = '\n'.join(('def clean(df):', "\treturn df.rename(columns={'a': 'b'})"))
		match_try = '\n'.join(('def f(x, p):', '\tmatch x:', '\t\tcase 1:', "\t\t\tfh = open(p, 'r')", '\t\t\ttry:', '\t\t\t\treturn fh.read()', '\t\t\tfinally:', '\t\t\t\tfh.close()'))
		self.assertTrue(any(('ATOMICITY_UNFSYNCED_REPLACE' in e for e in PythonAtomicitySpecification.check_source('a.py', path_rep))))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', df_ren))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', match_try))
		chk = CodeOperationalAtomicityCheck()
		base = '\n'.join(('def f(p):', "\tp.write_text('x', encoding='utf-8')"))
		shifted = '# moved\n' + base
		c_shift = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(path='mod.py', surface='code_file'), raw_text=shifted, baseline_text=base)
		self.assertEqual((), chk.evaluate(c_shift))
		nul_d = self._TMP / 't8'
		nul_d.mkdir(parents=True, exist_ok=True)
		(nul_d / 'cfg.json').write_bytes(b'\x00')
		self.assertEqual(1, len(ResourceAtomicitySpecification.check_files(nul_d, ('cfg.json',))))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		try_in = '\n'.join(('def f(p):', '\ttry:', "\t\tfh = open(p, 'r')", '\t\treturn fh.read()', '\tfinally:', '\t\tfh.close()'))
		try_star = '\n'.join(('def f(p):', '\ttry:', "\t\tfh = open(p, 'r')", '\texcept* OSError:', '\t\tpass', '\tfinally:', '\t\tfh.close()'))
		nested_if = '\n'.join(('def f(c, p):', '\tif c:', "\t\tp.write_text('x', encoding='utf-8')"))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', try_in))
		self.assertEqual([], PythonAtomicitySpecification.check_source('a.py', try_star))
		self.assertEqual(1, len(PythonAtomicitySpecification.check_source('a.py', nested_if)))
	# 2026-12-31
	# "Implement polyglot operational atomicity gate and AspectCatalog registration":
	# https://github.com/dmitry-ai/harness/issues/1470
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		sh_bad = 'php bin/magento maintenance:enable'
		sh_ok = 'trap cleanup EXIT; php bin/magento maintenance:enable; php bin/magento maintenance:disable'
		self.assertTrue(any(('ATOMICITY_MAINTENANCE_NO_TRAP' in e for e in PolyglotAtomicitySpecification.check_source('deploy.sh', sh_bad))))
		self.assertEqual([], PolyglotAtomicitySpecification.check_source('deploy.sh', sh_ok))
		d = self._TMP / 't10'
		d.mkdir(parents=True, exist_ok=True)
		(d / 'app.mjs').write_text('\n'.join(('// comment', "fs.writeFileSync(p, 'x')", 'fs.renameSync(a, b)', '// ATOMICITY-OK: note')) + '\n', encoding='utf-8', newline='\n')
		surf = ResourceAtomicitySpecification.extract_mutation_surface(d, ('app.mjs',))
		self.assertEqual({'atomicity_ok', 'file_replace', 'file_write'}, {it['kind'] for it in surf})
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		d = self._TMP / 't11'
		(d / 'state').mkdir(parents=True, exist_ok=True)
		(d / 'a.ps1').write_text("Set-Content -Path $p -Value 'x'\n", encoding='utf-8', newline='\n')
		(d / 'state/app.lock').write_text('1\n', encoding='utf-8', newline='\n')
		(d / 'cfg.json').write_bytes(b'\x00\x00')
		viols = StagedGates(d, ['a.ps1', 'state/app.lock', 'cfg.json'], use_index=False, policy=TurnAspectPolicy.empty()).verify_per_file()
		self.assertTrue(any(('ATOMICITY_DIRECT_WRITE' in v for v in viols)))
		self.assertTrue(any(('ATOMICITY_TRACKED_RUNTIME_STATE' in v for v in viols)))
		self.assertTrue(any(('ATOMICITY_NUL_BYTE_CORRUPTION' in v for v in viols)))
		waivable = AspectCatalog.default_registry().waivable_ids()
		waived = TurnAspectPolicy(grants={'gate.arch_audit': frozenset({'any', 'code_file'})})
		self.assertTrue('gate.arch_audit' in waivable and 'code.operational_atomicity' in waivable)
		self.assertEqual([], StagedGates(d, ['a.ps1', 'state/app.lock', 'cfg.json'], use_index=False, policy=waived).verify_per_file())
	# 2026-12-31
	# "Route atomicity targets and 0x00 blobs universally in StagedGates":
	# https://github.com/dmitry-ai/harness/issues/1476
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		d = self._TMP / 't12'
		d.mkdir(parents=True, exist_ok=True)
		with patch('Df.Harness.Gate.StagedGates.Enforcement.git_index_text', return_value=None), patch('Df.Harness.Gate.StagedGates.GitBatchBlobReader.read_batch_bytes', return_value={':cfg.json': b'\x00', 'HEAD:cfg.json': b'{}'}):
			v_new = StagedGates(d, ['cfg.json'], use_index=True, policy=TurnAspectPolicy.empty()).verify_per_file()
		with patch('Df.Harness.Gate.StagedGates.Enforcement.git_index_text', return_value=None), patch('Df.Harness.Gate.StagedGates.GitBatchBlobReader.read_batch_bytes', return_value={':cfg.json': b'\x00', 'HEAD:cfg.json': b'\x00'}):
			v_old = StagedGates(d, ['cfg.json'], use_index=True, policy=TurnAspectPolicy.empty()).verify_per_file()
		self.assertTrue(any(('ATOMICITY_NUL_BYTE_CORRUPTION' in v for v in v_new)))
		self.assertEqual([], v_old)