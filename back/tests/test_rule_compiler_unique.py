from odge.ontology.concepts import OntologySnapshot
from odge.governance_ir.ontology_rules_v2 import PolicySnapshot, ConceptPolicy
from odge.governance_ir.rule_compiler_v2 import ReviewedBinding, compile_rules


def test_compile_unique_and_accepted_values():
    ontology = OntologySnapshot.model_validate(
        dict(
            ontology_id="medical",
            version="1",
            concepts=[
                dict(
                    concept_id="sex",
                    label="性别",
                    semantic_type="category",
                    physical_types=["string"],
                )
            ],
        )
    )
    policies = PolicySnapshot(
        ontology_id="medical",
        ontology_version="1",
        policy_version="p1",
        policies=(
            ConceptPolicy(
                concept_id="sex",
                normalize="trim",
                required=True,
                unique=True,
                accepted_values=("M", "F"),
            ),
        ),
    )
    binding = ReviewedBinding(
        project_id="p",
        snapshot_id="s",
        ontology_id="medical",
        ontology_version="1",
        field_id="f1",
        concept_id="sex",
        review_id="r1",
    )
    dag, _ = compile_rules(
        project_id="p",
        snapshot_id="s",
        input_hash="0" * 64,
        ontology=ontology,
        policies=policies,
        bindings=[binding],
        field_types={"f1": "string"},
    )
    kinds = [n.operator.kind for n in dag.nodes]
    assert kinds == [
        "NORMALIZE",
        "VALIDATE",
        "UNIQUE",
        "ACCEPTED_VALUES",
    ]


def test_unique_fields_scopes_to_named_field_only():
    ontology = OntologySnapshot.model_validate(
        dict(
            ontology_id="medical",
            version="1",
            concepts=[
                dict(
                    concept_id="patient",
                    label="患者",
                    semantic_type="person_identifier",
                    physical_types=["string"],
                )
            ],
        )
    )
    policies = PolicySnapshot(
        ontology_id="medical",
        ontology_version="1",
        policy_version="p1",
        policies=(
            ConceptPolicy(
                concept_id="patient",
                normalize="trim",
                required=True,
                unique=True,
                unique_fields=("f0",),
            ),
        ),
    )
    bindings = [
        ReviewedBinding(
            project_id="p",
            snapshot_id="s",
            ontology_id="medical",
            ontology_version="1",
            field_id="f0",
            concept_id="patient",
            review_id="r1",
        ),
        ReviewedBinding(
            project_id="p",
            snapshot_id="s",
            ontology_id="medical",
            ontology_version="1",
            field_id="f8",
            concept_id="patient",
            review_id="r2",
        ),
    ]
    dag, _ = compile_rules(
        project_id="p",
        snapshot_id="s",
        input_hash="0" * 64,
        ontology=ontology,
        policies=policies,
        bindings=bindings,
        field_types={"f0": "string", "f8": "string"},
    )
    unique_fields = [
        n.operator.field_id for n in dag.nodes if n.operator.kind == "UNIQUE"
    ]
    assert unique_fields == ["f0"]
