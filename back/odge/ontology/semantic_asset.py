"""本体增强数据：字段、资料依据、概念、关系和规则的最小契约。"""
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceField(Contract):
    field_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    physical_type: str
    examples: tuple[str | int | float | bool, ...] = ()


class DocumentExcerpt(Contract):
    source_id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class OntologyContext(Contract):
    """仅由调用方提供经过授权的数据内容和资料片段。"""
    dataset_id: str = Field(min_length=1)
    fields: tuple[SourceField, ...] = Field(min_length=1)
    # 少量完整行，仅辅助跨字段关系；字段语义以 examples 为准。
    sample_rows: tuple[dict[str, str | int | float | bool | None], ...] = ()
    documents: tuple[DocumentExcerpt, ...] = ()

    @model_validator(mode="after")
    def check_scope(self):
        ids = {f.field_id for f in self.fields}
        if len(ids) != len(self.fields):
            raise ValueError("Duplicate field ID")
        if any(set(row) - ids for row in self.sample_rows):
            raise ValueError("Unknown sample field")
        if len({d.source_id for d in self.documents}) != len(self.documents):
            raise ValueError("Duplicate source ID")
        return self


class SemanticConcept(Contract):
    concept_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)


class FieldMeaning(Contract):
    field_id: str
    business_name: str = Field(default="", max_length=200)
    concept_id: str | None = None
    description: str
    source_ids: tuple[str, ...] = ()


class SemanticRelation(Contract):
    subject: str
    predicate: str = Field(min_length=1)
    object: str
    source_ids: tuple[str, ...] = ()


class SemanticRule(Contract):
    """自然语言业务约束，不作为可执行代码。"""
    concept_id: str
    description: str = Field(min_length=1)
    source_ids: tuple[str, ...] = ()


class OntologyDraft(Contract):
    concepts: tuple[SemanticConcept, ...]
    mappings: tuple[FieldMeaning, ...]
    relations: tuple[SemanticRelation, ...] = ()
    rules: tuple[SemanticRule, ...] = ()


def validate_draft(context: OntologyContext, draft: OntologyDraft) -> OntologyDraft:
    """仅检查结构与引用完整性；不把结构合法等同于语义正确。"""
    concepts = {c.concept_id for c in draft.concepts}
    fields = {f.field_id for f in context.fields}
    sources = {d.source_id for d in context.documents}
    mapped = {m.field_id for m in draft.mappings}
    if len(concepts) != len(draft.concepts):
        raise ValueError("Duplicate concept ID")
    if mapped != fields or len(mapped) != len(draft.mappings):
        raise ValueError("Every source field must appear exactly once")
    for mapping in draft.mappings:
        if mapping.concept_id is not None and mapping.concept_id not in concepts:
            raise ValueError("Unknown mapped concept")
    for relation in draft.relations:
        if relation.subject not in concepts or relation.object not in concepts:
            raise ValueError("Unknown relation endpoint")
    for rule in draft.rules:
        if rule.concept_id not in concepts:
            raise ValueError("Unknown rule concept")
    for item in (*draft.mappings, *draft.relations, *draft.rules):
        if set(item.source_ids) - sources:
            raise ValueError("Unknown document reference")
    return draft
