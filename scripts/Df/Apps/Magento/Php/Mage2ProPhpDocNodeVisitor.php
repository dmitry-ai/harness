<?php
# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Split PHPStan bootstrap and stub into one-class PascalCase files":
# https://github.com/dmitry-ai/harness/issues/1638
namespace Df\Harness\PhpStan;
use PhpParser\Comment\Doc;
use PhpParser\Node;
use PhpParser\Node\{Arg, FunctionLike};
use PhpParser\Node\Expr\{Array_, Assign, AssignOp, AssignRef, CallLike, Closure, List_, Throw_ as ExprThrow, Variable};
use PhpParser\Node\Stmt\{Catch_, ClassConst, ClassLike, ElseIf_, Expression, For_, Foreach_, Global_, If_, Nop, Property, Return_, Static_, Switch_, Throw_ as StmtThrow, TryCatch, While_};
use PhpParser\NodeVisitorAbstract as _P;
if (class_exists(_P::class) && !class_exists(Mage2ProPhpDocNodeVisitor::class, false)) {
	/**
	 * 2026-12-31
	 * "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	 * https://github.com/dmitry-ai/harness/issues/1451
	 * 2027-01-01
	 * "Split PHPStan bootstrap and stub into one-class PascalCase files":
	 * https://github.com/dmitry-ai/harness/issues/1638
	 * 2027-01-01
	 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
	 * https://github.com/dmitry-ai/harness/issues/1647
	 * @used-by scripts/Df/Apps/Magento/Php/Test/PhpStanBootstrap.php
	 * @used-by scripts/Df/Apps/Magento/Verify/PhpStanRunner.py
	 */
	final class Mage2ProPhpDocNodeVisitor extends _P {
		/**
		 * 2026-12-31
		 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
		 * https://github.com/dmitry-ai/harness/issues/1475
		 * 2027-01-01
		 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
		 * https://github.com/dmitry-ai/harness/issues/1647
		 * @override
		 * @see \PhpParser\NodeVisitorAbstract::beforeTraverse()
		 * @used-by \PhpParser\NodeTraverser::traverse()
		 * @param Node[] $nodes
		 * @return Node[]
		 */
		function beforeTraverse(array $nodes):array {
			$this->_pushedIds = $this->_stmtScopes = [];
			$this->_scopeStack = [[]];
			self::relocateTrailingVarDocs($nodes);
			return self::relocateScopedVarDocs($nodes, [], $this->_stmtScopes);
		}

		/**
		 * 2026-12-31
		 * @override
		 * @see \PhpParser\NodeVisitorAbstract::enterNode()
		 * @used-by \PhpParser\NodeTraverser::traverseNode()
		 * @return null
		 */
		function enterNode(Node $node) {
			# 2027-01-01
			# "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
			# https://github.com/dmitry-ai/harness/issues/1647
			$id = spl_object_id($node);
			if ($node instanceof FunctionLike) {
				$this->_scopeStack[] = self::extractHeaderVars($node);
				$this->_pushedIds[$id] = true;
			}
			elseif (isset($this->_stmtScopes[$id]) || ($hdr = self::extractHeaderVars($node))) {
				$this->_scopeStack[] = array_merge($this->_scopeStack ? end($this->_scopeStack) : [], $this->_stmtScopes[$id] ?? [], $hdr ?? self::extractHeaderVars($node));
				$this->_pushedIds[$id] = true;
			}
			# 2026-12-31
			# "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
			# https://github.com/dmitry-ai/harness/issues/1475
			if (property_exists($node, 'stmts') && is_array($node->stmts)) {
				self::relocateTrailingVarDocs($node->stmts);
				$node->stmts = self::relocateScopedVarDocs($node->stmts, $this->_scopeStack ? end($this->_scopeStack) : [], $this->_stmtScopes);
			}
			if ($comments = $node->getComments()) {
				$changed = false;
				$updated = [];
				foreach ($comments as $c) {
					if ($c instanceof Doc && false !== stripos($t = $c->getText(), 'array(') && ($n = self::normalizeDoc($t)) !== $t) {
						$c = new Doc($n, $c->getStartLine(), $c->getStartFilePos(), $c->getStartTokenPos(), $c->getEndLine(), $c->getEndFilePos(), $c->getEndTokenPos());
						$changed = true;
					}
					$updated[] = $c;
				}
				if ($changed) {$node->setAttribute('comments', $updated);}
			}
			return null;
		}

		/**
		 * 2027-01-01
		 * "Extend Mage2ProPhpDocNodeVisitor for block-opening and scoped @var tags":
		 * https://github.com/dmitry-ai/harness/issues/1647
		 * @override
		 * @see \PhpParser\NodeVisitorAbstract::leaveNode()
		 * @used-by \PhpParser\NodeTraverser::traverseNode()
		 * @return null
		 */
		function leaveNode(Node $node) {
			if (isset($this->_pushedIds[$id = spl_object_id($node)])) {
				unset($this->_pushedIds[$id]);
				if (1 < count($this->_scopeStack)) {array_pop($this->_scopeStack);}
			}
			return null;
		}

		/**
		 * 2026-12-31
		 * @used-by self::enterNode()
		 * @used-by self::normalizeDoc()
		 * @used-by \Df\Harness\PhpStan\Test\PhpStanBootstrap::t01()
		 */
		static function normalizeDoc(string $doc):string {
			$r = '';
			for ($pos = 0, $len = strlen($doc); $pos < $len;) {
				if (false === ($hit = stripos($doc, 'array(', $pos))) {$r .= substr($doc, $pos); break;}
				$prev = 0 < $hit ? $doc[$hit - 1] : ' ';
				if (ctype_alnum($prev) || '_' === $prev || '\\' === $prev || null === ($split = self::findTopArrowAndClose($doc, $hit + 6, $len))) {
					$r .= substr($doc, $pos, $hit + 6 - $pos);
					$pos = $hit + 6;
				}
				else {
					[$arrow, $close] = $split;
					if (null === $arrow && '' === ($inner = trim(substr($doc, $hit + 6, $close - ($hit + 6))))) {$r .= substr($doc, $pos, $close + 1 - $pos);}
					elseif (null === $arrow) {$r .= substr($doc, $pos, $hit - $pos) . 'array<int, ' . self::normalizeDoc($inner) . '>';}
					else {
						$k = self::normalizeDoc(trim(substr($doc, $hit + 6, $arrow - ($hit + 6))));
						$v = self::normalizeDoc(trim(substr($doc, $arrow + 2, $close - ($arrow + 2))));
						$r .= substr($doc, $pos, $hit - $pos) . "array<{$k}, {$v}>";
					}
					$pos = $close + 1;
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::collectBoundVars()
		 * @used-by self::collectDirectBindings()
		 * @param array<string, bool> $out
		 */
		private static function collectAssignTarget(Node $target, array &$out):void {
			if ($target instanceof Variable && is_string($target->name)) {$out[$target->name] = true;}
			elseif ($target instanceof Array_ || $target instanceof List_) {foreach ($target->items as $it) {if (null !== $it) {self::collectAssignTarget($it->value, $out);}}}
		}

		/**
		 * 2027-01-01
		 * @used-by self::extractHeaderVars()
		 * @used-by self::lowerIntoBranches()
		 * @used-by self::placeForBoundStmt()
		 * @used-by self::relocateScopedVarDocs()
		 * @used-by self::stmtBindsVar()
		 * @param array<string, bool> $out
		 */
		private static function collectBoundVars(Node $node, array &$out):void {
			self::walkScope($node, static function(Node $n) use(&$out):bool {
				if ($n instanceof Assign || $n instanceof AssignOp || $n instanceof AssignRef) {self::collectAssignTarget($n->var, $out);}
				else {self::collectDirectBindings($n, $out);}
				return false;
			});
		}

		/**
		 * 2027-01-01
		 * @used-by self::collectBoundVars()
		 * @used-by self::extractHeaderVars()
		 * @used-by self::isNativeVarTarget()
		 * @param array<string, bool> $out
		 */
		private static function collectDirectBindings(Node $node, array &$out):void {
			if ($node instanceof Foreach_) {
				if ($node->keyVar instanceof Node) {self::collectAssignTarget($node->keyVar, $out);}
				self::collectAssignTarget($node->valueVar, $out);
			}
			elseif ($node instanceof Catch_ && $node->var instanceof Variable && is_string($node->var->name)) {$out[$node->var->name] = true;}
			elseif ($node instanceof Static_) {foreach ($node->vars as $sv) {if (is_string($sv->var->name)) {$out[$sv->var->name] = true;}}}
			elseif ($node instanceof Global_) {foreach ($node->vars as $gv) {if ($gv instanceof Variable && is_string($gv->name)) {$out[$gv->name] = true;}}}
		}

		/**
		 * 2027-01-01
		 * @used-by self::enterNode()
		 * @return array<string, bool>
		 */
		private static function extractHeaderVars(Node $node):array {
			$r = [];
			if ($node instanceof FunctionLike) {
				foreach ($node->getParams() as $p) {if ($p->var instanceof Variable && is_string($p->var->name)) {$r[$p->var->name] = true;}}
				if ($node instanceof Closure) {foreach ($node->uses as $u) {if (is_string($u->var->name)) {$r[$u->var->name] = true;}}}
			}
			elseif ($node instanceof Foreach_) {self::collectBoundVars($node->expr, $r); self::collectDirectBindings($node, $r);}
			elseif ($node instanceof Catch_) {self::collectDirectBindings($node, $r);}
			elseif ($node instanceof If_ || $node instanceof ElseIf_ || $node instanceof While_) {self::collectBoundVars($node->cond, $r);}
			elseif ($node instanceof For_) {foreach (array_merge($node->init, $node->cond) as $e) {self::collectBoundVars($e, $r);}}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::lowerIntoBranches()
		 * @used-by self::relocateScopedVarDocs()
		 * @param Node[] $list
		 * @param array<string, bool> $defined
		 */
		private static function findForwardBinder(array $list, int $start, string $var, array $defined):?int {
			$r = null;
			for ($j = $start, $n = count($list); $j < $n; $j++) {if ($list[$j] instanceof Node && self::stmtBindsVar($list[$j], $var, [$list, $j, $defined])) {$r = $j; break;}}
			return $r;
		}

		/**
		 * 2026-12-31
		 * @used-by self::normalizeDoc()
		 * @return mixed[]|null
		 */
		private static function findTopArrowAndClose(string $s, int $start, int $len):?array {
			$depth = 0;
			$arrow = $r = null;
			for ($i = $start; $i < $len; $i++) {
				$ch = $s[$i];
				if (('=' === $ch || '-' === $ch) && $i + 1 < $len && '>' === $s[$i + 1]) {if ('=' === $ch && 0 === $depth && null === $arrow) {$arrow = $i;} $i++;}
				elseif ("\n" === $ch || "\r" === $ch) {break;}
				elseif ('(' === $ch || '<' === $ch || '{' === $ch || '[' === $ch) {$depth++;}
				elseif (')' === $ch) {if (0 === $depth) {$r = [$arrow, $i]; break;} $depth--;}
				elseif (('>' === $ch || '}' === $ch || ']' === $ch) && 0 < $depth) {$depth--;}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::lowerIntoBranches()
		 * @used-by self::placeForBoundStmt()
		 */
		private static function hasLocalVarDoc(Node $node, string $var):bool {
			$r = false;
			foreach ($node->getComments() as $c) {if ($c instanceof Doc && $var === self::singleVarTagName($c->getText())) {$r = true; break;}}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::relocateScopedVarDocs()
		 */
		private static function isNativeVarTarget(Node $stmt, string $var):bool {
			$lhs = [];
			if ($stmt instanceof Expression && ($stmt->expr instanceof Assign || $stmt->expr instanceof AssignOp || $stmt->expr instanceof AssignRef)) {self::collectAssignTarget($stmt->expr->var, $lhs);}
			else {self::collectDirectBindings($stmt, $lhs);}
			return isset($lhs[$var]) || $stmt instanceof Property || $stmt instanceof ClassConst || $stmt instanceof FunctionLike || $stmt instanceof ClassLike;
		}

		/**
		 * 2027-01-01
		 * @used-by self::placeForBoundStmt()
		 * @param array<string, bool> $defined
		 */
		private static function lowerIntoBranches(Node $stmt, string $var, Doc $doc, array $defined):void {
			$holders = $stmt instanceof If_
				? array_merge([$stmt], $stmt->elseifs, null !== $stmt->else ? [$stmt->else] : [])
				: ($stmt instanceof Switch_ ? $stmt->cases : ($stmt instanceof TryCatch ? array_merge([$stmt], $stmt->catches, null !== $stmt->finally ? [$stmt->finally] : []) : []))
			;
			foreach ($holders as $h) {
				if (!is_array($h->stmts) || !$h->stmts) {continue;}
				$hBound = [];
				self::collectBoundVars($h instanceof ElseIf_ ? $h->cond : $h, $hBound);
				if ($h instanceof ElseIf_ && isset($hBound[$var]) && !self::hasLocalVarDoc($h->stmts[0], $var)) {
					$ln = max(1, $h->getStartLine());
					array_unshift($h->stmts, new Nop(['comments' => [$doc], 'endLine' => $ln, 'startLine' => $ln]));
				}
				elseif (!($h instanceof ElseIf_) && isset($hBound[$var])) {
					$bIdx = self::findForwardBinder($h->stmts, 0, $var, $defined);
					if (null !== $bIdx && !self::hasLocalVarDoc($h->stmts[$bIdx], $var) && !($h->stmts[$bIdx] instanceof Return_ || $h->stmts[$bIdx] instanceof StmtThrow || ($h->stmts[$bIdx] instanceof Expression && $h->stmts[$bIdx]->expr instanceof ExprThrow)) && self::varReferencedAfter($h->stmts, $bIdx + 1, $var)) {
						$ln = max(1, $h->stmts[$bIdx]->getEndLine());
						array_splice($h->stmts, $bIdx + 1, 0, [new Nop(['comments' => [$doc], 'endLine' => $ln, 'startLine' => $ln])]);
					}
				}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::relocateScopedVarDocs()
		 * @param array{after: Doc[], defined: array<string, bool>} $state
		 */
		private static function placeForBoundStmt(Node $stmt, string $var, Doc $doc, array &$state):void {
			if (!($stmt instanceof Return_ || $stmt instanceof StmtThrow || ($stmt instanceof Expression && $stmt->expr instanceof ExprThrow))) {
				$hb = [];
				if ($stmt instanceof If_ || $stmt instanceof While_) {self::collectBoundVars($stmt->cond, $hb);}
				elseif ($stmt instanceof Foreach_) {self::collectBoundVars($stmt->expr, $hb);}
				elseif ($stmt instanceof For_) {foreach (array_merge($stmt->init, $stmt->cond) as $e) {self::collectBoundVars($e, $hb);}}
				if (isset($hb[$var]) && property_exists($stmt, 'stmts') && is_array($stmt->stmts) && (!$stmt->stmts || !self::hasLocalVarDoc($stmt->stmts[0], $var))) {
					$ln = max(1, $stmt->getStartLine());
					array_unshift($stmt->stmts, new Nop(['comments' => [$doc], 'endLine' => $ln, 'startLine' => $ln]));
				}
				self::lowerIntoBranches($stmt, $var, $doc, $state['defined']);
				$state['after'][] = $doc;
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::beforeTraverse()
		 * @used-by self::enterNode()
		 * @param Node[] $stmts
		 * @param array<string, bool> $knownVars
		 * @param array<int, array<string, bool>> $stmtScopes
		 * @return Node[]
		 */
		private static function relocateScopedVarDocs(array $stmts, array $knownVars, array &$stmtScopes):array {
			$list = array_values($stmts);
			$n = count($list);
			$defined = $knownVars;
			$before = $after = [];
			for ($i = 0; $i < $n; $i++) {
				if (!(($stmt = $list[$i]) instanceof Node)) {continue;}
				$stmtScopes[spl_object_id($stmt)] = $defined;
				if ($comments = $stmt->getComments()) {
					$kept = [];
					$changed = false;
					foreach ($comments as $c) {
						if ($c instanceof Doc && null !== ($var = self::singleVarTagName($c->getText())) && !self::isNativeVarTarget($stmt, $var)) {
							$selfBinds = self::stmtBindsVar($stmt, $var, [$list, $i, $defined]);
							if (($stmt instanceof Foreach_ || $stmt instanceof Static_ || $stmt instanceof Global_) && isset($defined[$var]) && !$selfBinds) {
								$before[$i][] = $c;
								$changed = true;
								continue;
							}
							$tIdx = $selfBinds ? $i : self::findForwardBinder($list, $i + 1, $var, $defined);
							if (null !== $tIdx) {
								$after[$tIdx] = $after[$tIdx] ?? [];
								$st = ['after' => &$after[$tIdx], 'defined' => $defined];
								self::placeForBoundStmt($list[$tIdx], $var, $c, $st);
								$changed = true;
								continue;
							}
						}
						$kept[] = $c;
					}
					if ($changed) {$stmt->setAttribute('comments', $kept);}
				}
				self::collectBoundVars($stmt, $defined);
			}
			$r = [];
			for ($i = 0; $i < $n; $i++) {
				$sLn = $list[$i] instanceof Node ? max(1, $list[$i]->getStartLine()) : 1;
				$eLn = $list[$i] instanceof Node ? max(1, $list[$i]->getEndLine()) : 1;
				foreach ($before[$i] ?? [] as $doc) {$r[] = new Nop(['comments' => [$doc], 'endLine' => $sLn, 'startLine' => $sLn]);}
				$r[] = $list[$i];
				foreach ($after[$i] ?? [] as $doc) {$r[] = new Nop(['comments' => [$doc], 'endLine' => $eLn, 'startLine' => $eLn]);}
			}
			return $r;
		}

		/**
		 * 2026-12-31
		 * "Fix mage2pro PHPDoc normalization in Mage2ProPhpDocNodeVisitor":
		 * https://github.com/dmitry-ai/harness/issues/1475
		 * @used-by self::beforeTraverse()
		 * @used-by self::enterNode()
		 * @param mixed[] $stmts
		 */
		private static function relocateTrailingVarDocs(array $stmts):void {
			$list = array_values($stmts);
			for ($i = 0, $n = count($list); $i + 1 < $n; $i++) {
				if (($prev = $list[$i]) instanceof Node && ($next = $list[$i + 1]) instanceof Node && 0 < ($end = $prev->getEndLine()) && ($comments = $next->getComments())) {
					$kept = $moved = [];
					foreach ($comments as $c) {
						if ($c instanceof Doc && $c->getStartLine() === $end && false !== strpos($c->getText(), '@var')) {$moved[] = $c;}
						else {$kept[] = $c;}
					}
					if ($moved) {
						$prev->setAttribute('comments', array_merge($prev->getComments(), $moved));
						$next->setAttribute('comments', $kept);
					}
				}
			}
		}

		/**
		 * 2027-01-01
		 * @used-by self::hasLocalVarDoc()
		 * @used-by self::relocateScopedVarDocs()
		 */
		private static function singleVarTagName(string $doc):?string {
			$r = null;
			if (1 === preg_match_all('/@var\b/', $doc) && false !== ($pos = strpos($doc, '@var'))) {
				$s = substr($doc, $pos + 4);
				$tail = '';
				$depth = 0;
				for ($i = 0, $len = strlen($s); $i < $len && "\n" !== $s[$i] && "\r" !== $s[$i]; $i++) {
					$ch = $s[$i];
					if ('(' === $ch || '<' === $ch || '[' === $ch || '{' === $ch) {$depth++;}
					elseif (')' === $ch || '>' === $ch || ']' === $ch || '}' === $ch) {$depth = max(0, $depth - 1);}
					elseif (0 === $depth) {$tail .= $ch;}
				}
				if (1 === preg_match('/(?:^|\s)\$([a-zA-Z_\x80-\xff][a-zA-Z0-9_\x80-\xff]*)\b/', $tail, $m)) {$r = $m[1];}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::findForwardBinder()
		 * @used-by self::relocateScopedVarDocs()
		 * @param array{0: Node[], 1: int, 2: array<string, bool>} $ctx
		 */
		private static function stmtBindsVar(Node $stmt, string $var, array $ctx):bool {
			[$list, $idx, $defined] = $ctx;
			$bound = [];
			self::collectBoundVars($stmt, $bound);
			$r = isset($bound[$var]);
			if (!$r && !isset($defined[$var])) {
				$hit = false;
				self::walkScope($stmt, static function(Node $n) use($var, &$hit):bool {
					if ($n instanceof CallLike && !$n->isFirstClassCallable()) {
						foreach ($n->getArgs() as $a) {if ($a instanceof Arg && $a->value instanceof Variable && $a->value->name === $var) {$hit = true; break;}}
					}
					return $hit;
				});
				$r = $hit && self::varReferencedAfter($list, $idx + 1, $var);
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::lowerIntoBranches()
		 * @used-by self::stmtBindsVar()
		 * @param Node[] $list
		 */
		private static function varReferencedAfter(array $list, int $start, string $var):bool {
			$r = false;
			for ($j = $start, $n = count($list); $j < $n && !$r; $j++) {
				if ($list[$j] instanceof Node) {
					self::walkScope($list[$j], static function(Node $nd) use($var, &$r):bool {if ($nd instanceof Variable && $nd->name === $var) {$r = true;} return $r;});
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::collectBoundVars()
		 * @used-by self::stmtBindsVar()
		 * @used-by self::varReferencedAfter()
		 * @used-by self::walkScope()
		 */
		private static function walkScope(Node $node, callable $fn):bool {
			$r = (bool)$fn($node);
			if (!$r && !($node instanceof FunctionLike || $node instanceof ClassLike)) {
				foreach ($node->getSubNodeNames() as $name) {
					$sub = $node->$name;
					if ($sub instanceof Node && self::walkScope($sub, $fn)) {$r = true; break;}
					if (is_array($sub)) {foreach ($sub as $it) {if ($it instanceof Node && self::walkScope($it, $fn)) {$r = true; break 2;}}}
				}
			}
			return $r;
		}

		/**
		 * 2027-01-01
		 * @used-by self::beforeTraverse()
		 * @used-by self::enterNode()
		 * @used-by self::leaveNode()
		 * @var array<int, bool>
		 */
		private $_pushedIds = [];

		/**
		 * 2027-01-01
		 * @used-by self::beforeTraverse()
		 * @used-by self::enterNode()
		 * @used-by self::leaveNode()
		 * @var array<int, array<string, bool>>
		 */
		private $_scopeStack = [];

		/**
		 * 2027-01-01
		 * @used-by self::beforeTraverse()
		 * @used-by self::enterNode()
		 * @var array<int, array<string, bool>>
		 */
		private $_stmtScopes = [];
	}
}