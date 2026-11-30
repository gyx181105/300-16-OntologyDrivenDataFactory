from odge.profiling.models import FieldProfile, FieldStatistics
from odge.semantic.classifier import SemanticClassifier
from odge.semantic.type_system import SemanticType

def profile(name):
    return FieldProfile(ordinal=0,name=name,inferred_type="date",type_confidence=1,
        statistics=FieldStatistics(sample_count=10,null_count=0,distinct_count=10,null_ratio=0),
        patterns={"iso_date_shape":1.0})

def test_date_shape_does_not_imply_birth_date():
    result=SemanticClassifier().recognize(profile("event_x"))
    assert result.kind==SemanticType.DATE
    assert all(c.kind not in {SemanticType.BIRTH_DATE, SemanticType.ADMISSION_TIME}
               for c in result.candidates)

def test_explicit_birth_date_role_preserved():
    assert SemanticClassifier().recognize(profile("birth_date")).kind==SemanticType.BIRTH_DATE

def test_explicit_admission_role_preserved():
    assert SemanticClassifier().recognize(profile("admission_date")).kind==SemanticType.ADMISSION_TIME
