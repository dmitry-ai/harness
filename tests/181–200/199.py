# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.MagentoCoreReuseCheck import MagentoCoreReuseCheck
from Df.Apps.Magento.Common.CoreHelperCatalog import CoreHelperCatalog
from Df.Apps.Magento.Common.CoreHelperIdiomMatcher import CoreHelperIdiomMatcher
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_add_registered_parsers
import argparse
import json
import tempfile
import unittest
# 2026-12-30
# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
# https://github.com/dmitry-ai/harness/issues/1437
class T199(unittest.TestCase):
	_JENC = 'json_encode'
	_PHP = '<?php\n'
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			core = self._seed_mini_core(Path(td).resolve() / 'core')
			cat = CoreHelperCatalog.load(core, cache_dir=Path(td).resolve() / 'cache')
			fns = cat['functions']
			self.assertTrue({'dfa', 'dfc', 'df_sort', 'df_json_encode', 'dfa_unique_fast', 'df_metadata_pool', 'df_conn', 'df_table'}.issubset(fns))
			self.assertEqual('df_sort', cat['stdlib_wrappers'].get('sort', ('',))[0])
			self.assertEqual('df_json_encode', cat['stdlib_wrappers'].get(self._JENC, ('',))[0])
			self.assertEqual('dfa_unique_fast', cat['stdlib_wrappers'].get('array_unique', ('',))[0])
			self.assertNotIn('dfa_repeated', cat['stdlib_wrappers'].get('array_unique', ()))
			self.assertIn('df_metadata_pool', cat['service_facades'].get('Magento\\Framework\\EntityManager\\MetadataPool', ()))
			self.assertIn('df_conn', cat['method_facades'].get('Magento\\Framework\\App\\ResourceConnection::getConnection', ()))
			self.assertIn('df_table', cat['method_facades'].get('Magento\\Framework\\App\\ResourceConnection::getTableName', ()))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			core, cdir = (self._seed_mini_core(base / 'core'), base / 'cache')
			c1 = CoreHelperCatalog.load(core, cache_dir=cdir)
			CoreHelperCatalog.clear_memory_cache()
			c2 = CoreHelperCatalog.load(core, cache_dir=cdir)
			self.assertFalse(c1['from_cache'])
			self.assertTrue(c2['from_cache'])
			self.assertEqual(c1['tree_sha'], c2['tree_sha'])
			(core / 'Core/lib/extra.php').write_text(self._PHP + 'function df_extra_join(array $a):string {return implode(",", $a);}', encoding='utf-8')
			c3 = CoreHelperCatalog.load(core, cache_dir=cdir)
			self.assertFalse(c3['from_cache'])
			self.assertNotEqual(c1['tree_sha'], c3['tree_sha'])
			self.assertEqual(1, len(list(cdir.glob('*.json'))))
			self.assertIn('df_extra_join', c3['stdlib_wrappers'].get('implode', ()))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			core = self._seed_mini_core(Path(td).resolve() / 'core')
			cat = CoreHelperCatalog.load(core, cache_dir=Path(td).resolve() / 'cache')
			bad = '\n'.join(('<?php', 'use Magento\\Framework\\{EntityManager\\MetadataPool as MP, App\\ResourceConnection as RC};', 'final class Img {', '\tfunction f(array $r, RC $rc, $user, string $s):void {', '\t\tsort($r);', '\t\t$mp = df_o(MP::class);', '\t\t$c = $rc->getConnection();', "\t\t$c2 = df_o(RC::class)->getConnection();", "\t\t$t = $rc->getTableName('catalog');", '\t\t$id = $user->getId();', f'\t\t$j = {self._JENC}($r);', "\t\t$p = 0 === strpos($s, 'a');", "\t\t$ci = false !== stripos($s, 'a');", '\t}', '}'))
			hits = CoreHelperIdiomMatcher.match_source('Catalog/Img.php', bad, cat)
			msgs = '\n'.join((m for _, m in hits))
			for want in ('df_sort', 'df_metadata_pool', 'df_conn', 'df_table', 'df_json_encode', 'df_starts_with', 'df_contains_ci'):
				self.assertIn(want, msgs, f'missing {want} in:\n{msgs}')
			self.assertNotIn('getId', msgs)
			safe = '\n'.join(('<?php', f'// sort($r); {self._JENC}($r);', 'final class Ok {', '\tfunction f(array $r, $obj):array {', '\t\t$x = $obj->getConnection();', '\t\treturn df_sort($r);', '\t}', '}'))
			self.assertEqual([], CoreHelperIdiomMatcher.match_source('Catalog/Ok.php', safe, cat))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			core = self._seed_mini_core(Path(td).resolve() / 'core')
			bad_test = '\n'.join(('<?php', 'namespace Df\\Catalog\\Test;', 'final class Image {', '\tfunction t01():void {', '\t\t$r = [2, 1];', '\t\tsort($r);', f'\t\t$j = {self._JENC}($r);', '\t}', '}'))
			_, ctx_t = StageAdapter.for_git_staged('Catalog/Test/Image.php', bad_test, repo_root=str(core), surface='code_file')
			vs_t = MagentoCoreReuseCheck().evaluate(ctx_t)
			self.assertTrue(any(('df_sort' in v.message for v in vs_t)), vs_t)
			self.assertTrue(any(('df_json_encode' in v.message for v in vs_t)), vs_t)
			ok_own = '\n'.join(('<?php', 'function df_sort_custom(array $a):array {', '\tsort($a);', '\treturn $a;', '}'))
			_, ctx_own = StageAdapter.for_git_staged('Core/lib/array/sort.php', ok_own, repo_root=str(core), surface='code_file')
			self.assertEqual((), MagentoCoreReuseCheck().evaluate(ctx_own))
			bad_o = '\n'.join(('<?php', 'use Magento\\Framework\\EntityManager\\MetadataPool as MP;', 'function df_bad():MP {', '\treturn df_o(MP::class);', '}'))
			_, ctx_o = StageAdapter.for_git_staged('Framework/lib/db/o.php', bad_o, repo_root=str(core), surface='code_file')
			self.assertTrue(any(('df_metadata_pool' in v.message for v in MagentoCoreReuseCheck().evaluate(ctx_o))))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			core = self._seed_mini_core(Path(td).resolve() / 'core')
			p = argparse.ArgumentParser()
			sub = p.add_subparsers(dest='cmd')
			self.assertTrue(dfh_add_registered_parsers(sub, target_cmd='magento-core-search'))
			ns = p.parse_args(['magento-core-search', 'MetadataPool', '--core-root', str(core), '--format', 'text'])
			spec = REGISTRY['magento-core-search']
			res = spec['handler'](ns)
			self.assertTrue(res['valid'] and CoreHelperCatalog.exec_cli(ns)['valid'], res)
			self.assertTrue(any(('df_metadata_pool' == m['name'] for m in res['matches'])), res)
			self.assertIn('df_metadata_pool', spec['text_fn'](res, ns))
			self.assertIn('df_metadata_pool', CoreHelperCatalog.format_text(res))
	# 2027-01-01
	# "Prevent CoreHelperCatalog.resolve_core_root from escaping tempfile.gettempdir()":
	# https://github.com/dmitry-ai/harness/issues/1616
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			empty_repo = root / 'ws/vendor/mage2pro/core'
			empty_repo.mkdir(parents=True, exist_ok=True)
			(empty_repo / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
			self.assertIsNone(CoreHelperCatalog.resolve_core_root(empty_repo))
			fake_m = root / 'm_latest'
			seeded = self._seed_mini_core(fake_m / 'Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯/vendor/mage2pro/core')
			self.assertEqual(seeded.resolve(), CoreHelperCatalog.resolve_core_root(empty_repo, m_latest_root=fake_m))
			local_core = self._seed_mini_core(root / 'local/vendor/mage2pro/core')
			self.assertEqual(local_core.resolve(), CoreHelperCatalog.resolve_core_root(root / 'local'))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`T199._seed_mini_core()`
	@classmethod
	def _mini_core_php(cls) -> dict[str, str]:
		j = cls._JENC
		return {
			'Core/lib/array/other/repeated.php': 'function dfa_repeated(array $a):array {return array_values(array_unique(array_diff_key($a, array_unique($a))));}',
			'Core/lib/array/other/unique_fast.php': 'function dfa_unique_fast(array $a):array {return array_keys(@array_flip($a));}',
			'Core/lib/array/select/.php': 'function dfa(array $a, $k, $d = null) {return array_key_exists($k, $a) ? $a[$k] : $d;}',
			'Core/lib/array/sort.php': 'function df_sort(array $a):array {$c = new Collator(""); $c->sort($a); return $a;}',
			'Core/lib/cache/main.php': 'function dfc($o, callable $f) {return $f();}',
			'Core/lib/json.php': f'function df_json_encode($v):string {{return {j}($v);}}\nfunction df_ejs($v):string {{return {j}($v);}}\nfunction df_json_decode($s) {{return json_decode($s, true);}}',
			'Core/lib/text/contains/.php': 'function df_contains(string $h, string $n):bool {return false !== strpos($h, $n);}',
			'Core/lib/text/contains/ci.php': 'function df_contains_ci(string $h, string $n):bool {return df_contains(mb_strtoupper($h), mb_strtoupper($n));}',
			'Core/lib/text/starts-ends.php': '/** 0 === strpos() @see str_starts_with() */\nfunction df_starts_with(string $h, string $n):bool {return $n === substr($h, 0, strlen($n));}',
			'Eav/lib/o.php': 'use Magento\\Framework\\EntityManager\\MetadataPool;\nfunction df_metadata_pool():MetadataPool {return df_o(MetadataPool::class);}',
			'Framework/lib/db/o.php': 'use Magento\\Framework\\App\\ResourceConnection as R;\nfunction df_db_resource():R {return df_o(R::class);}',
			'Framework/lib/db/conn.php': 'function df_conn():object {return df_db_resource()->getConnection();}',
			'Framework/lib/db/table.php': 'function df_table($n):string {return df_db_resource()->getTableName($n);}',
		}
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	# @used-by :meth:`T199.t1()`
	# @used-by :meth:`T199.t2()`
	# @used-by :meth:`T199.t3()`
	# @used-by :meth:`T199.t4()`
	# @used-by :meth:`T199.t5()`
	# @used-by :meth:`T199.t6()`
	@classmethod
	def _seed_mini_core(cls, core: Path) -> Path:
		core.mkdir(parents=True, exist_ok=True)
		(core / 'composer.json').write_text(json.dumps({'name': 'mage2pro/core', 'type': 'magento2-module'}), encoding='utf-8')
		for rel, body in cls._mini_core_php().items():
			fp = core / rel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(cls._PHP + body, encoding='utf-8')
		return core
if '__main__' == __name__:
	unittest.main()