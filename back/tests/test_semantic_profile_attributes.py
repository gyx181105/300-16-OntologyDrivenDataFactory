import pytest
from odge.profiling.profiler import profile_fields
from odge.semantic.classifier import SemanticClassifier

def attributes(values):
    profile=profile_fields(["opaque"],[[v] for v in values]).fields[0]
    return SemanticClassifier().recognize(profile).descriptor.attributes

def test_mixed_numeric_shapes():
    a=attributes(["12","1.25",None,"abc"])
    assert a.sample_count==4
    assert a.non_null_count==3
    assert a.integer_shape_ratio==pytest.approx(1/3)
    assert a.decimal_shape_ratio==pytest.approx(1/3)
    assert a.mean_length==pytest.approx(3)
    assert a.fixed_length is False

def test_temporal_shape_is_not_validity():
    a=attributes(["2024-02-29","2023-02-29"])
    assert a.patterns["iso_date_shape"]==1
    assert a.valid_temporal_ratio==.5
    assert a.fixed_length is True

def test_missing_sample_has_no_shape_measurement():
    a=attributes([None," "])
    assert a.non_null_count==0
    assert a.valid_temporal_ratio is None
    assert a.integer_shape_ratio is None
    assert a.fixed_length is None
    assert a.mean_length is None
