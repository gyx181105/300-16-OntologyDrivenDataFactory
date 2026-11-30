from odge.semantic.models import SemanticCandidate
from odge.semantic.unknown_detection import assess, decide
from odge.semantic.type_system import SemanticType as T
from odge.semantic.classifier import SemanticClassifier
from odge.profiling.profiler import profile_fields

def candidate(kind,score,**evidence):
    return SemanticCandidate(kind=kind,score=score,evidence=evidence)

def test_empty():
    kind,r=assess([])
    assert kind==T.UNKNOWN and r.status=="unknown"
    assert r.top_score is None and r.score_gap is None

def test_tie_even_at_zero_margin():
    kind,r=assess([candidate(T.DATE,.8),candidate(T.BIRTH_DATE,.8)],margin=0)
    assert kind==T.UNKNOWN and r.status=="ambiguous"
    assert r.score_gap==0

def test_named_conflict_blocks_fallback():
    kind,r=assess([candidate(T.DATE,.9),candidate(T.BIRTH_DATE,.49,lexical=1,temporal_conflict=1)])
    assert kind==T.UNKNOWN and r.status=="conflicted"

def test_conflicted_candidate_cannot_win_at_low_threshold():
    kind,r=assess([candidate(T.DATE,.49,physical_conflict=1)],threshold=.1)
    assert kind==T.UNKNOWN and r.status=="conflicted"

def test_legacy_decide_contract():
    assert decide([candidate(T.DATE,.8)])==(T.DATE,"candidate_selected")

def test_classifier_reports_conflict():
    p=profile_fields(["birth_date"],[["2023-02-29"]]*3).fields[0]
    r=SemanticClassifier().recognize(p)
    assert r.kind==T.UNKNOWN and r.uncertainty.status=="conflicted"
    assert r.review_required

def test_full_candidate_count_before_truncation():
    candidates=[candidate(T.DATE,.8),candidate(T.BIRTH_DATE,.79)]
    _,r=assess(candidates)
    assert r.candidate_count==2 and r.status=="ambiguous"
