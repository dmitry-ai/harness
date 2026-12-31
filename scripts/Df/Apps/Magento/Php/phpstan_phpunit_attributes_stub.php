<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Stub PHPUnit 12 Test attribute in PhpStanRunner for PHPUnit 9 stores":
# https://github.com/dmitry-ai/harness/issues/1480
namespace PHPUnit\Framework\Attributes;
use Attribute;
if (!class_exists(Test::class, false)) {
	/**
	 * 2026-12-31
	 * "Stub PHPUnit 12 Test attribute in PhpStanRunner for PHPUnit 9 stores":
	 * https://github.com/dmitry-ai/harness/issues/1480
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
	 */
	#[Attribute(Attribute::TARGET_METHOD)]
	final class Test {}
}