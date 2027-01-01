<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
namespace Df\Harness\PhpUnit\Test;
# 2026-12-31
# "Support root Magento worktree autoloading in phpunit_worktree_bootstrap.php":
# https://github.com/dmitry-ai/harness/issues/1478
use Acme\RootDemo\Helper as RootDemoHelper;
use Composer\Autoload\ClassLoader;
# 2027-01-01
# "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
# https://github.com/dmitry-ai/harness/issues/1654
use Df\Harness\PhpUnit\PhpUnitWorktreeBootstrap as Boot;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\TestCase as _P;
/**
 * 2026-12-31
 * "Define BP constant in phpunit_worktree_bootstrap.php":
 * https://github.com/dmitry-ai/harness/issues/1477
 */
final class PhpUnitBootstrap extends _P {
	/**
	 * 2026-12-31
	 * "Define BP constant in phpunit_worktree_bootstrap.php":
	 * https://github.com/dmitry-ai/harness/issues/1477
	 * @test
	 */
	#[Test]
	function t01():void {
		$mRoot = rtrim((string)getenv('DF_PHPUNIT_MAGENTO_ROOT'), '/\\');
		self::assertTrue('' !== $mRoot && defined('BP'));
		self::assertSame($mRoot, constant('BP'));
	}

	/**
	 * 2026-12-31
	 * "Support root Magento worktree autoloading in phpunit_worktree_bootstrap.php":
	 * https://github.com/dmitry-ai/harness/issues/1478
	 * @test
	 */
	#[Test]
	function t02():void {
		$tmp = str_replace('\\', '/', realpath(sys_get_temp_dir()) ?: sys_get_temp_dir()) . '/df-wt-boot-' . uniqid('', true);
		$before = spl_autoload_functions() ?: [];
		try {
			mkdir("$tmp/app/code/Acme/RootDemo", 0777, true);
			mkdir("$tmp/app/etc", 0777, true);
			touch("$tmp/app/code/Acme/RootDemo/Helper.php");
			touch("$tmp/app/etc/NonComposerComponentRegistration.php");
			touch("$tmp/extra_funcs.php");
			$loader = new ClassLoader();
			$loader->set('', ['/orig/app/code']);
			$mf = ['autoload' => ['files' => ['app/etc/NonComposerComponentRegistration.php', 'extra_funcs.php'], 'psr-0' => ['' => ['app/code/']]]];
			# 2027-01-01
			# "Refactor phpunit_worktree_bootstrap.php into PhpUnitWorktreeBootstrap class":
			# https://github.com/dmitry-ai/harness/issues/1654
			self::assertTrue(class_exists(Boot::class));
			self::assertNull(Boot::shiftCliTarget(__FILE__));
			Boot::applyOverride($loader, $mf, $tmp, 'acme/m2');
			self::assertSame(["$tmp/app/code", '/orig/app/code'], $loader->getFallbackDirs());
			self::assertSame(
				strtolower("$tmp/app/code/Acme/RootDemo/Helper.php")
				,strtolower(str_replace('\\', '/', (string)$loader->findFile(RootDemoHelper::class)))
			);
			$inc = array_map(static function(string $p):string {return strtolower(str_replace('\\', '/', $p));}, get_included_files());
			self::assertTrue(in_array(strtolower("$tmp/extra_funcs.php"), $inc, true));
			self::assertFalse(in_array(strtolower("$tmp/app/etc/NonComposerComponentRegistration.php"), $inc, true));
		}
		finally {
			foreach (spl_autoload_functions() ?: [] as $fn) {
				if (!in_array($fn, $before, true)) {
					spl_autoload_unregister($fn);
				}
			}
			self::rmTree($tmp);
		}
	}

	/**
	 * 2026-12-31
	 * "Support root Magento worktree autoloading in phpunit_worktree_bootstrap.php":
	 * https://github.com/dmitry-ai/harness/issues/1478
	 * @used-by self::rmTree()
	 * @used-by self::t02()
	 */
	private static function rmTree(string $dir):void {
		if (is_dir($dir)) {
			foreach (scandir($dir) ?: [] as $e) {
				if ('.' !== $e && '..' !== $e) {
					$p = "$dir/$e";
					if (is_dir($p)) {
						self::rmTree($p);
					}
					else {
						unlink($p);
					}
				}
			}
			rmdir($dir);
		}
	}
}