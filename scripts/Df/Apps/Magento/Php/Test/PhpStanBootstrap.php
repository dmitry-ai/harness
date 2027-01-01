<?php
# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
namespace Df\Harness\PhpStan\Test;
use Composer\Autoload\ClassLoader;
use Df\Harness\PhpStan\Mage2ProPhpDocNodeVisitor as V;
use Df\Harness\PhpStan\Mage2ProUnionTypeNodeResolverExtension as U;
use PhpParser\Comment;
use PhpParser\Comment\Doc;
use PhpParser\Node\Expr\Variable;
use PhpParser\Node\Stmt\Expression;
use PhpParser\Node\Stmt\Foreach_;
use PhpParser\Node\Stmt\Function_;
use PhpParser\NodeTraverser;
use PHPStan\Analyser\ConstantResolver;
use PHPStan\Analyser\NameScope;
use PHPStan\PhpDoc\TypeNodeResolver;
use PHPStan\PhpDoc\TypeNodeResolverExtension;
use PHPStan\PhpDoc\TypeNodeResolverExtensionRegistry;
use PHPStan\PhpDoc\TypeNodeResolverExtensionRegistryProvider;
use PHPStan\PhpDocParser\Ast\Type\IdentifierTypeNode;
use PHPStan\PhpDocParser\Ast\Type\TypeNode;
use PHPStan\PhpDocParser\Ast\Type\UnionTypeNode;
use PHPStan\Reflection\InitializerExprTypeResolver;
use PHPStan\Reflection\ReflectionProvider\ReflectionProviderProvider;
use PHPStan\TrinaryLogic;
use PHPStan\Type\BenevolentUnionType;
use PHPStan\Type\NullType;
use PHPStan\Type\ObjectType;
use PHPStan\Type\Type;
use PHPStan\Type\TypeAliasResolverProvider;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\MockObject\Stub;
use PHPUnit\Framework\TestCase as _P;
use ReflectionClass as RC;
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
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		self::assertTrue((new RC(\Df\Harness\PhpStan\PhpStanAutoloader::class))->getMethod('load')->isPublic());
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
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @test
	 */
	#[Test]
	function t03():void {
		$ext = new U(); /** @var U $ext */
		$scope = new NameScope(null, []);
		$iNode = new IdentifierTypeNode('IReq');
		$cNode = new IdentifierTypeNode('HttpReq');
		$oNode = new IdentifierTypeNode('Other');
		$nNode = new IdentifierTypeNode('null');
		$map = ['HttpReq' => self::stubObj('HttpReq', null), 'IReq' => self::stubObj('IReq', 'HttpReq'), 'Other' => self::stubObj('Other', null), 'null' => new NullType()];
		$leaf = self::createStub(TypeNodeResolverExtension::class); /** @var TypeNodeResolverExtension&Stub $leaf */
		$leaf->method('resolve')->willReturnCallback(static function(TypeNode $n) use($map):?Type {return $n instanceof IdentifierTypeNode ? ($map[$n->name] ?? null) : null;});
		$reg = self::createStub(TypeNodeResolverExtensionRegistry::class); /** @var TypeNodeResolverExtensionRegistry&Stub $reg */
		$reg->method('getExtensions')->willReturn([$ext, $leaf]);
		$regP = self::createStub(TypeNodeResolverExtensionRegistryProvider::class); /** @var TypeNodeResolverExtensionRegistryProvider&Stub $regP */
		$regP->method('getRegistry')->willReturn($reg);
		$res = new TypeNodeResolver(
			$regP
			,self::createStub(ReflectionProviderProvider::class)
			,self::createStub(TypeAliasResolverProvider::class)
			,(new RC(ConstantResolver::class))->newInstanceWithoutConstructor()
			,(new RC(InitializerExprTypeResolver::class))->newInstanceWithoutConstructor()
		);
		$ext->setTypeNodeResolver($res);
		$got = $ext->resolve(new UnionTypeNode([$iNode, $cNode]), $scope);
		self::assertInstanceOf(BenevolentUnionType::class, $got);
		self::assertCount(2, $got->getTypes());
		self::assertNull($ext->resolve(new UnionTypeNode([$iNode, $cNode, $nNode]), $scope));
		self::assertNull($ext->resolve(new UnionTypeNode([$iNode, $oNode]), $scope));
		self::assertNull($ext->resolve($iNode, $scope));
	}

	/**
	 * 2026-12-31
	 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
	 * https://github.com/dmitry-ai/harness/issues/1475
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @override
	 * @see \PHPUnit\Framework\TestCase::setUpBeforeClass()
	 * @used-by \PHPUnit\Framework\TestCase::run()
	 */
	static function setUpBeforeClass():void {
		$v = str_replace('\\', '/', dirname((new RC(ClassLoader::class))->getFileName(), 2));
		if (is_file($phar = "{$v}/phpstan/phpstan/phpstan.phar")) {
			require_once "phar://{$phar}/vendor/autoload.php";
		}
		# 2027-01-01
		# "Split PHPStan bootstrap and stub into one-class PascalCase files":
		# https://github.com/dmitry-ai/harness/issues/1638
		require_once dirname(__DIR__) . '/PhpStanAutoloader.php';
	}

	/**
	 * 2027-01-01
	 * "Preserve Interface|Concrete unions in PhpStanRunner via BenevolentUnionType resolver":
	 * https://github.com/dmitry-ai/harness/issues/1618
	 * @used-by self::t03()
	 */
	private static function stubObj(string $name, ?string $sub):ObjectType {
		$r = self::createStub(ObjectType::class); /** @var ObjectType&Stub $r */
		$r->method('getClassName')->willReturn($name);
		$r->method('equals')->willReturnCallback(static function($other) use($name):bool {
			return $other instanceof ObjectType && $name === $other->getClassName();
		});
		$r->method('isSuperTypeOf')->willReturnCallback(static function($other) use($name, $sub):TrinaryLogic {
			$hit = $other instanceof ObjectType && ($name === $other->getClassName() || $sub === $other->getClassName());
			return $hit ? TrinaryLogic::createYes() : TrinaryLogic::createNo();
		});
		return $r;
	}
}