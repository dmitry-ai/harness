# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Implement Sound Lexical Xref AST type resolver and Tier-0 comment-drift guard": https://github.com/dmitry-ai/harness/issues/922
from __future__ import annotations
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import ClassVar
@dataclass(frozen=True, slots=True)
class TypeLattice:
	UNKNOWN: ClassVar[TypeLattice]
	instances: frozenset[str] = frozenset()
	classes: frozenset[str] = frozenset()
	elem: frozenset[str] = frozenset()
	tuple_slots: tuple[frozenset[str], ...] | None = None
	raises_exc: frozenset[str] = frozenset()
	map_kv: tuple[frozenset[str], frozenset[str]] | None = None
	cm_yield: frozenset[str] = frozenset()
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_subscript()`
	def index_val(self, idx: int) -> TypeLattice:
		if None is self.tuple_slots:
			r = TypeLattice.of_instances(self.elem)
		else:
			r = TypeLattice.of_instances(self.tuple_slots[idx] | self.elem) if -len(self.tuple_slots) <= idx < len(self.tuple_slots) else TypeLattice.UNKNOWN
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_assign()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.walk_function()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_class_field()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_sym_return()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_call_return()`
	# @used-by :meth:`TypeLattice.join()`
	def is_empty(self) -> bool:
		return not (self.instances or self.classes or self.elem or self.tuple_slots or self.raises_exc or self.map_kv or self.cm_yield)
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_iter_elem()`
	def iter_elem(self) -> frozenset[str]:
		base = self.seq_elem()
		return base | self.map_kv[0] if None is not self.map_kv else base
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__join_narrow()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_boolop()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_expr_ext()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_jump_or_def()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_recv_call()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__eval_binding_list()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__special_call_ret()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_annotation()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_call_return()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_subscript()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_with_as()`
	# @used-by :meth:`TypeLattice.join_all()`
	# @used-by :meth:`TypeLattice.join_envs()`
	# @used-by :meth:`test_sound_lexical_xref.SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
	def join(self, other: TypeLattice) -> TypeLattice:
		if TypeLattice.UNKNOWN is self or self.is_empty():
			r = other
		elif TypeLattice.UNKNOWN is other or other.is_empty() or self == other:
			r = self
		else:
			slots, extra = TypeLattice.__join_slots(self.tuple_slots, other.tuple_slots)
			r = TypeLattice(self.instances | other.instances, self.classes | other.classes, self.elem | other.elem | extra, slots, self.raises_exc | other.raises_exc, TypeLattice.__join_map(self.map_kv, other.map_kv), self.cm_yield | other.cm_yield)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__attr_call_ret()`
	def map_method(self, attr: str) -> TypeLattice:
		r = TypeLattice.of_elem(self.elem) if None is self.map_kv and 'copy' == attr else TypeLattice.UNKNOWN
		if None is not self.map_kv:
			ks, vs = self.map_kv
			r = TypeLattice.of_instances(vs) if attr in ('get', 'pop', 'setdefault') else {'copy': TypeLattice.of_map(ks, vs), 'keys': TypeLattice.of_elem(ks), 'values': TypeLattice.of_elem(vs)}.get(attr, TypeLattice.UNKNOWN)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_subscript()`
	# @used-by :meth:`TypeLattice.iter_elem()`
	def seq_elem(self) -> frozenset[str]:
		return self.elem if None is self.tuple_slots else self.elem.union(*self.tuple_slots)
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_subscript()`
	def slice_val(self) -> TypeLattice:
		return TypeLattice.of_elem(self.elem)
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__bind_target()`
	def unpack_slots(self, count: int) -> list[TypeLattice]:
		s = self.tuple_slots
		return [TypeLattice.of_instances(x) for x in s] if None is not s and len(s) == count else [TypeLattice.of_instances(self.elem)] * count
	# @used-by :meth:`TypeLattice.join()`
	@staticmethod
	def __join_map(a: tuple[frozenset[str], frozenset[str]] | None, b: tuple[frozenset[str], frozenset[str]] | None) -> tuple[frozenset[str], frozenset[str]] | None:
		return (a[0] | b[0], a[1] | b[1]) if None is not a and None is not b else (a or b)
	# @used-by :meth:`TypeLattice.join()`
	@staticmethod
	def __join_slots(a: tuple[frozenset[str], ...] | None, b: tuple[frozenset[str], ...] | None) -> tuple[tuple[frozenset[str], ...] | None, frozenset[str]]:
		if None is a and None is b:
			r: tuple[tuple[frozenset[str], ...] | None, frozenset[str]] = (None, frozenset())
		elif None is not a and None is not b and len(a) == len(b):
			r = (tuple((x | y for x, y in zip(a, b))), frozenset())
		else:
			r = (None, (frozenset().union(*a) if a else frozenset()) | (frozenset().union(*b) if b else frozenset()))
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_member_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__dunder_ret()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__recv_call_ret()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_member_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_sub_ann()`
	@classmethod
	def join_all(cls, vals: Iterable[TypeLattice]) -> TypeLattice:
		r = cls.UNKNOWN
		for v in vals:
			r = r.join(v)
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_loop()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_match()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_try()`
	# @used-by :meth:`TypeLattice.merge_branches()`
	@classmethod
	def join_envs(cls, envs: Sequence[dict[str, TypeLattice]]) -> dict[str, TypeLattice]:
		r: dict[str, TypeLattice] = {}
		for env in envs:
			for k, val in env.items():
				r[k] = r[k].join(val) if k in r else val
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_if()`
	@classmethod
	def merge_branches(cls, pre: dict[str, TypeLattice], t_env: dict[str, TypeLattice], e_env: dict[str, TypeLattice], pos: dict[str, TypeLattice], neg: dict[str, TypeLattice], t_exits: bool, e_exits: bool) -> dict[str, TypeLattice]:
		if (not t_exits) and (not e_exits):
			cls.revert_narrowed(t_env, pre, pos)
			cls.revert_narrowed(e_env, pre, neg)
			r = cls.join_envs((t_env, e_env))
		elif not t_exits:
			r = t_env
		else:
			r = pre if e_exits else e_env
		return r
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_member_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_free_name()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.seed_fn_env()`
	# @used-by :meth:`test_sound_lexical_xref.SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
	@classmethod
	def of_class(cls, ck: str) -> TypeLattice:
		return cls(classes=frozenset((ck,))) if ck else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_sub_ann()`
	@classmethod
	def of_classes(cls, cks: Iterable[str]) -> TypeLattice:
		return cls(classes=fs) if (fs := frozenset((c for c in cks if c))) else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_sub_ann()`
	@classmethod
	def of_cm(cls, cks: Iterable[str]) -> TypeLattice:
		return cls(cm_yield=fs) if (fs := frozenset((c for c in cks if c))) else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__bind_target()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_coll()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_comp()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_mapper()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_container_ann()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_sub_ann()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__special_call_ret()`
	# @used-by :meth:`TypeLattice.map_method()`
	# @used-by :meth:`TypeLattice.slice_val()`
	@classmethod
	def of_elem(cls, cks: Iterable[str]) -> TypeLattice:
		return cls(elem=fs) if (fs := frozenset((c for c in cks if c))) else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__attr_call_ret()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_class_field()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_recv_call()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_container_ann()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_annotation()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.seed_fn_env()`
	# @used-by :meth:`test_sound_lexical_xref.SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
	@classmethod
	def of_instance(cls, ck: str) -> TypeLattice:
		return cls(instances=frozenset((ck,))) if ck else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_comp()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_expr_rest()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_handler()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_loop()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_mapper()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__compute_recv_call()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__special_call_ret()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.extract_narrowing()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_attr()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_call_return()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_subscript()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.resolve_with_as()`
	# @used-by :meth:`TypeLattice.index_val()`
	# @used-by :meth:`TypeLattice.map_method()`
	# @used-by :meth:`TypeLattice.unpack_slots()`
	@classmethod
	def of_instances(cls, cks: Iterable[str]) -> TypeLattice:
		return cls(instances=fs) if (fs := frozenset((c for c in cks if c))) else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_coll()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_comp()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_container_ann()`
	# @used-by :meth:`TypeLattice.map_method()`
	@classmethod
	def of_map(cls, ks: Iterable[str], vs: Iterable[str]) -> TypeLattice:
		kf, vf = (frozenset((c for c in ks if c)), frozenset((c for c in vs if c)))
		return cls(map_kv=(kf, vf)) if kf or vf else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__special_call_ret()`
	# @used-by :meth:`test_sound_lexical_xref.SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
	@classmethod
	def of_raises(cls, cks: Iterable[str]) -> TypeLattice:
		return cls(raises_exc=fs) if (fs := frozenset((c for c in cks if c))) else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_coll()`
	# @used-by :meth:`Df.Harness.Xref.Python.TypeResolver.TypeResolver.__resolve_sub_ann()`
	# @used-by :meth:`test_sound_lexical_xref.SoundLexicalXrefTests.test_05_f18_f19_f20_type_lattice_class_aliases_and_receiver_binding()`
	@classmethod
	def of_tuple(cls, slots: Sequence[frozenset[str]]) -> TypeLattice:
		t = tuple((frozenset((c for c in s if c)) for s in slots))
		return cls(tuple_slots=t) if t and any(t) else cls.UNKNOWN
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_if()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_loop()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_match()`
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_try()`
	@staticmethod
	def replace_env(dst: dict[str, TypeLattice], src: dict[str, TypeLattice]) -> None:
		dst.clear()
		dst.update(src)
	# @used-by :meth:`Df.Harness.Xref.Python.ScopeEnv.ScopeEnv.__walk_boolop()`
	# @used-by :meth:`TypeLattice.merge_branches()`
	@staticmethod
	def revert_narrowed(b_env: dict[str, TypeLattice], pre: dict[str, TypeLattice], nar: dict[str, TypeLattice]) -> None:
		for k, nv in nar.items():
			if b_env.get(k) == nv:
				if k in pre:
					b_env[k] = pre[k]
				else:
					b_env.pop(k, None)
TypeLattice.UNKNOWN = TypeLattice()
