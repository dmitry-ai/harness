<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
namespace Df\Harness\PhpStan\Test;
use Df\Harness\PhpStan\Mage2ProPhpDocNodeVisitor as V;
use PhpParser\Comment;
use PhpParser\Comment\Doc;
use PhpParser\Node\Expr\Variable;
use PhpParser\Node\Stmt\Expression;
use PhpParser\Node\Stmt\Foreach_;
use PhpParser\Node\Stmt\Function_;
use PhpParser\NodeTraverser;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\TestCase as _P;
/**
 * 2026-12-31
 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
 * https://github.com/dmitry-ai/harness/issues/1475
 */
final class PhpStanBootstrap extends _P {
	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * @test
	 */
	#[Test]
	function t01():void {
		self::assertSame('@param array<int, int|string> $a', V::normalizeDoc('@param array(int|string) $a'));
		self::assertSame(
			'@return array<int, array<string, mixed>>'
			,V::normalizeDoc('@return array(array(string => mixed))')
		);
		self::assertSame(
			'@var array<string, array<int, int>> $x'
			,V::normalizeDoc('@var array(string => array(int)) $x')
		);
		self::assertSame('@var array() $empty', V::normalizeDoc('@var array() $empty'));
		self::assertSame('df_array(int)', V::normalizeDoc('df_array(int)'));
	}

	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * @test
	 */
	#[Test]
	function t02():void {
		$s1 = new Expression(new Variable('r'), ['endLine' => 10, 'startLine' => 10]);
		$s2 = new Foreach_(new Variable('items'), new Variable('item'), [], [
			'comments' => [
				new Doc('/** @var array(int|string) $r */', 10, -1, -1, 10)
				,new Comment('# keep', 11, -1, -1, 11)
			]
			,'endLine' => 13
			,'startLine' => 11
		]);
		$fn = new Function_('demo', ['stmts' => [$s1, $s2]], ['endLine' => 14, 'startLine' => 9]);
		$top1 = new Expression(new Variable('a'), ['endLine' => 2, 'startLine' => 2]);
		$top2 = new Foreach_(new Variable('a'), new Variable('v'), [], [
			'comments' => [new Doc('/** @var array(int) $a */', 2, -1, -1, 2)]
			,'endLine' => 4
			,'startLine' => 3
		]);
		$tr = new NodeTraverser();
		$tr->addVisitor(new V());
		$tr->traverse([$top1, $top2, $fn]);
		self::assertSame('/** @var array<int, int|string> $r */', $s1->getDocComment()?->getText());
		self::assertSame(['# keep'], array_map(static function(Comment $c):string {return $c->getText();}, $s2->getComments()));
		self::assertSame('/** @var array<int, int> $a */', $top1->getDocComment()?->getText());
		self::assertSame([], $top2->getComments());
	}

	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * @override
	 * @see \PHPUnit\Framework\TestCase::setUpBeforeClass()
	 * @used-by \PHPUnit\Framework\TestCase::run()
	 */
	static function setUpBeforeClass():void {require_once dirname(__DIR__) . '/phpstan_mage2pro_bootstrap.php';}
}