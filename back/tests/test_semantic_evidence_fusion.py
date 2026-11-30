import pytest
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.type_system import SemanticType as T

def recognize(name, values):
    return SemanticClassifier().recognize(profile_fields([name],[[v] for v in values]).fields[0])

def test_single_shape_is_insufficient():
    assert recognize("opaque",["2024-01-01"]).kind==T.UNKNOWN

def test_repeated_valid_dates_support_generic_type():
    r=recognize("opaque",["2024-01-01","2024-01-02","2024-01-03"])
    assert r.kind==T.DATE
    assert r.candidates[0].evidence["effective_pattern"]==1

@pytest.mark.parametrize("name",["opaque","birth_date","admission_date","date"])
def test_invalid_date_shape_cannot_override_validity(name):
    assert recognize(name,["2023-02-29"]*3).kind==T.UNKNOWN

def test_explicit_role_with_single_valid_value():
    assert recognize("birth_date",["2024-01-01"]).kind==T.BIRTH_DATE

def test_partial_validity_reduces_pattern():
    r=recognize("opaque",["2024-01-01","2024-01-02","2023-02-29"])
    c=next(c for c in r.candidates if c.kind==T.DATE)
    assert c.evidence["effective_pattern"]==pytest.approx(2/3)
    assert r.kind==T.UNKNOWN
