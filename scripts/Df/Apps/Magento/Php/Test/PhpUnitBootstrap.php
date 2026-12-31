<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
namespace Df\Harness\PhpUnit\Test;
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
}