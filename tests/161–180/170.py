# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.MagentoCoreReuseCheck import MagentoCoreReuseCheck
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
import atexit
import json
import tempfile
import unittest
# 2026-12-30
# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
# https://github.com/dmitry-ai/harness/issues/1336
class T170(unittest.TestCase):
	_ENG: GateEngine | None = None
	_PHP = '<?php\n'
	_SEED: dict[str, Path] = {}
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		bad_dfa = '<?php\nnamespace Df\\GraphQL;\nfinal class V { static function f(array $d, string $k):bool {return array_key_exists($k, $d) && null !== $d[$k];} }'
		bad_ci = '<?php\nnamespace Df\\GraphQL;\nfinal class H { static function eq(string $a, string $b):bool {return 0 === \\strcasecmp($a, $b);} }'
		bad_csv = "<?php\nnamespace Df\\GraphQL;\nfinal class H { static function p(string $s):array {return array_filter(array_map('trim', explode(',', $s)));} }"
		bad_int = "<?php\nnamespace Df\\Catalog;\nfinal class I { function f(array $r):array {return array_map('intval', $r);} }"
		bad_sub = "<?php\nnamespace Df\\Qa;\nfinal class F { function f(string $s):bool {return ($p = \\strpos($s, 'x')) !== false;} }"
		self.assertTrue(any(('dfa()' in v.message for v in self._eval('GraphQL/V.php', bad_dfa))))
		self.assertTrue(any(('df_strings_are_equal_ci()' in v.message for v in self._eval('GraphQL/H.php', bad_ci))))
		self.assertTrue(any(('df_csv_parse()' in v.message for v in self._eval('GraphQL/H.php', bad_csv))))
		self.assertTrue(any(('df_int_simple()' in v.message for v in self._eval('Catalog/I.php', bad_int))))
		self.assertTrue(any(('df_contains()' in v.message for v in self._eval('Qa/F.php', bad_sub))))
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok_lib = "<?php\nfunction df_int_simple($v):array {return array_map('intval', $v);}"
		ok_class_exists = '<?php\nnamespace Df\\GraphQL;\nfinal class P { function f():bool {return class_exists(\\stdClass::class);} }'
		ok_comment = "<?php\nnamespace Df\\GraphQL;\n/** array_map('intval', $x) false !== strpos($a, $b) */\nfinal class P { function f($d, $k) {return dfa($d, $k);} }"
		self.assertEqual((), self._eval('Core/lib/text/int.php', ok_lib))
		self.assertEqual((), self._eval('Qa/lib/int.php', ok_lib))
		self.assertEqual((), self._eval('GraphQL/P.php', ok_class_exists))
		self.assertEqual((), self._eval('GraphQL/P.php', ok_comment))
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		one = "<?php\nnamespace Df\\Catalog;\nfinal class I { function f(array $r):array {return array_map('intval', $r);} }"
		two = "<?php\nnamespace Df\\Catalog;\nfinal class I { function f(array $r):array {return array_map('intval', $r);} function g(string $s):bool {return false !== strpos($s, 'x');} }"
		self.assertEqual((), self._eval('Catalog/I.php', one, baseline=one))
		self.assertTrue(self._eval('Catalog/I.php', two, baseline=one))
		self.assertEqual((), self._eval('Catalog/I.php', one, pkg_dir=self._SEED['third']))
		self.assertTrue(self._eval('Catalog/I.php', one, pkg_dir=self._SEED['client']))
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		specs = AppRegistry.aspect_specs_for_apps(('magento',))
		self.assertIn(MagentoCoreReuseCheck.ASPECT_ID, {s.id for s in specs})
		nested = self._SEED['core'].parent / 'test/m/vendor/mage2pro/core'
		nested.mkdir(parents=True, exist_ok=True)
		(nested / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		self._seed_lib(nested)
		abs_p = (nested / 'Catalog/I.php').as_posix()
		bad = "<?php\nnamespace Df\\Catalog;\nfinal class I { function f(array $r):array {return array_map('intval', $r);} }"
		_, ctx = StageAdapter.for_pre_tool({'cwd': str(nested), 'toolCall': {'args': {'Path': abs_p}, 'name': 'write_file'}}, raw_text=bad, surface='code_file')
		self.assertTrue(MagentoCoreReuseCheck().evaluate(ctx))
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		safe_cases = (
			'<?php\nfunction f($a, $b):bool {return strcasecmp($a, $b) <= 0;}',
			'<?php\nfunction f($a, $b) {$x = 0; $c = strcasecmp($a, $b); return $c;}',
			'<?php\nfunction f($s) {$pos = strpos($s, ":"); $ok = false; return $ok;}',
			'<?php\nfunction f($k, $d, $g) {if (array_key_exists($k, $d) && null === $d[$k]) {$f = !$g;}}',
			"<?php\nfunction f($s) {return array_map('trim', explode(';', $s));}",
			'<?php\nfunction f($s) {return strpos($s, "x";}',
		)
		for idx, php in enumerate(safe_cases):
			self.assertEqual((), self._eval(f'GraphQL/Safe{idx}.php', php), f'false positive on case {idx}')
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by :meth:`T170.t1()`
	# @used-by :meth:`T170.t2()`
	# @used-by :meth:`T170.t3()`
	# @used-by :meth:`T170.t5()`
	def _eval(self, rel: str, raw: str, *, baseline: str | None=None, pkg_dir: Path | None=None) -> tuple:
		root = self._SEED['core'] if None is pkg_dir else pkg_dir
		tgt, ctx = StageAdapter.for_git_staged(rel, raw, baseline_text=baseline, repo_root=str(root), surface='code_file')
		if None is not baseline:
			eng = self._ENG
			r = tuple((v for v in eng.evaluate(Stage.GIT_STAGED, tgt, ctx)['violations'] if MagentoCoreReuseCheck.ASPECT_ID == v.aspect_id))
		else:
			r = MagentoCoreReuseCheck().evaluate(ctx)
		return r
	# 2026-12-30
	# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
	# https://github.com/dmitry-ai/harness/issues/1336
	# @used-by tests/161–180/170.py
	@classmethod
	def _seed(cls) -> dict[str, Path]:
		cls._td = tempfile.TemporaryDirectory()
		atexit.register(cls._td.cleanup)
		base = Path(cls._td.name).resolve()
		core, third, client = (base / 'core', base / 'third', base / 'client')
		for d, doc in ((core, {'name': 'mage2pro/core', 'type': 'magento2-module'}), (third, {'name': 'acme/standalone', 'type': 'magento2-module'}), (client, {'name': 'acme/client', 'require': {'mage2pro/core': '*'}, 'type': 'magento2-module'})):
			d.mkdir()
			(d / 'composer.json').write_text(json.dumps(doc), encoding='utf-8')
		# 2026-12-30
		# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
		# https://github.com/dmitry-ai/harness/issues/1437
		cls._seed_lib(core)
		cls._seed_lib(client / 'vendor/mage2pro/core', with_manifest=True)
		spec = next((s for s in AppRegistry.aspect_specs_for_apps(('magento',)) if MagentoCoreReuseCheck.ASPECT_ID == s.id))
		reg = AspectRegistry()
		reg.register(spec)
		cls._ENG = GateEngine(reg)
		return {'client': client, 'core': core, 'third': third}
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`T170._seed()`
	# @used-by :meth:`T170.t4()`
	@classmethod
	def _seed_lib(cls, core_root: Path, *, with_manifest: bool=False) -> None:
		if with_manifest:
			core_root.mkdir(parents=True, exist_ok=True)
			(core_root / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		files = {
			'Core/lib/array/find.php': 'function dfa(array $a, $k, $d = null) {return array_key_exists($k, $a) && null !== $a[$k] ? $a[$k] : $d;}',
			'Core/lib/text/contains.php': 'function df_contains(string $haystack, string $needle):bool {return false !== strpos($haystack, $needle);}',
			'Core/lib/text/csv.php': "function df_csv_parse(string $s):array {return array_filter(array_map('trim', explode(',', $s)));}",
			'Core/lib/text/eq.php': 'function df_strings_are_equal_ci(string $a, string $b):bool {return 0 === strcasecmp($a, $b);}',
			'Qa/lib/validation/assert/int.php': "function df_int_simple($v):array {return array_map('intval', $v);}",
		}
		for rel, body in files.items():
			p = core_root / rel
			p.parent.mkdir(parents=True, exist_ok=True)
			p.write_text(cls._PHP + body, encoding='utf-8')
# 2026-12-30
# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
# https://github.com/dmitry-ai/harness/issues/1336
T170._SEED = T170._seed()