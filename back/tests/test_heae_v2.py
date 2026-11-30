from odge.evidence.contracts import Candidate, Evidence
from odge.evidence.arbitration import arbitrate

def candidate(key="a", blocked=False):
    return Candidate(concept_id=key, violations=("physical",) if blocked else (),
        evidence=tuple(Evidence(concept_id=key, channel=channel, support=1, source="synthetic")
                       for channel in ("dense", "context", "semantic_llm")))

def test_proposed_requires_review():
    result = arbitrate([candidate()])
    assert result.status == "proposed"
    assert result.review_required

def test_hard_constraint():
    assert arbitrate([candidate(blocked=True)]).status == "unmapped"

def test_tie():
    assert arbitrate([candidate(), candidate("b")]).status == "ambiguous"

def test_correlated_evidence():
    items = tuple(Evidence(concept_id="a", channel=c, support=1, source="synthetic")
                  for c in ("dense", "lexical", "reranker"))
    assert arbitrate([Candidate(concept_id="a", evidence=items)]).status == "unmapped"
