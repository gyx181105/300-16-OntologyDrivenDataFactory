import pytest
from odge.semantic.name_parser import tokenize, composed_type
from odge.semantic.type_system import SemanticType as T
from odge.semantic.classifier import SemanticClassifier
from odge.profiling.models import FieldProfile, FieldStatistics

@pytest.mark.parametrize("name",["PAT_ADM_DT","patientAdmissionDate","PatientAdmissionDate","ＰＡＴ＿ＡＤＭ＿ＤＴ"])
def test_composed_admission(name):
    assert composed_type(name)==T.ADMISSION_TIME

@pytest.mark.parametrize("name",["previous_pat_adm_dt","pat_adm_dt_flag","pat_adm_dt_unit","notpatient_id","patient_id_hash"])
def test_unknown_modifiers_not_discarded(name):
    assert composed_type(name) is None

def test_token_boundaries():
    assert tokenize("patientID")==("patient","id")

def profile(physical):
    return FieldProfile(ordinal=0,name="PAT_ADM_DT",inferred_type=physical,type_confidence=1,
        statistics=FieldStatistics(sample_count=10,null_count=0,distinct_count=10,null_ratio=0),
        patterns={"iso_date_shape":1.0} if physical=="date" else {})

def test_composition_in_classifier():
    result=SemanticClassifier().recognize(profile("date"))
    assert result.kind==T.ADMISSION_TIME
    assert result.candidates[0].evidence["composition"]==.8
    assert result.review_required

def test_incompatible_physical_type():
    assert SemanticClassifier().recognize(profile("integer")).kind==T.UNKNOWN
