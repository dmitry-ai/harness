<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Split PHPStan bootstrap and stub into one-class PascalCase files":
# https://github.com/dmitry-ai/harness/issues/1638
namespace Df\Harness\PhpStan;
if (!class_exists(PhpStanAutoloader::class, false)) {
	/**
	 * 2027-01-01
	 * "Split PHPStan bootstrap and stub into one-class PascalCase files":
	 * https://github.com/dmitry-ai/harness/issues/1638
	 * @used-by scripts/Df/Apps/Magento/Php/PhpStanAutoloader.php
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
	 */
	final class PhpStanAutoloader {
		/**
		 * 2027-01-01
		 * @used-by self::register()
		 * @used-by \Df\Harness\PhpStan\Test\PhpStanBootstrap::t01()
		 */
		static function load(string $class):void {
			$pfx = __NAMESPACE__ . '\\';
			if (0 === strpos($class, $pfx)) {
				$rel = str_replace('\\', '/', substr($class, strlen($pfx)));
				if ('' !== $rel && '/' !== $rel[0] && false === strpos($rel, '..') && false === strpos($rel, "\0") && is_file($f = __DIR__ . "/{$rel}.php")) {
					require_once $f;
				}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by scripts/Df/Apps/Magento/Php/PhpStanAutoloader.php
		 */
		static function register():void {
			if (!self::$_registered) {
				self::$_registered = true;
				spl_autoload_register([self::class, 'load']);
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::register()
		 * @var bool
		 */
		private static $_registered = false;
	}
}
PhpStanAutoloader::register();