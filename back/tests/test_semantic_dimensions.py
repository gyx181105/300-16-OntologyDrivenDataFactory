from odge.profiling.models import FieldProfile, FieldStatistics
from odge.semantic.dimensions import describe, SemanticFamily
from odge.semantic.type_system import SemanticType


def profile(name="birth_date", physical="date", count=10):
    return FieldProfile(
        ordinal=0,
        name=name,
        inferred_type=physical,
        type_confidence=1,
        statistics=FieldStatistics(
            sample_count=count,
            null_count=0,
            distinct_count=count,
            null_ratio=0,
        ),
        patterns={"iso_date_shape": 1.0} if count else {},
    )


def test_all_legacy_types_have_descriptor():
    for kind in SemanticType:
        d = describe(profile(), kind)
        assert d.legacy_type == kind
        assert d.review_required


def test_birth_date_descriptor_family():
    d = describe(profile(), SemanticType.BIRTH_DATE)
    assert d.family == SemanticFamily.TEMPORAL
    assert d.business_role == SemanticType.BIRTH_DATE


def test_generic_date_has_no_business_role():
    d = describe(profile("event_x"), SemanticType.DATE)
    assert d.family == SemanticFamily.TEMPORAL
    assert d.business_role is None


def test_unknown_and_empty_profile_do_not_invent_role():
    d = describe(profile("opaque", "unknown", 0), SemanticType.UNKNOWN)
    assert d.family == SemanticFamily.UNKNOWN
    assert d.business_role is None
    assert d.attributes.distinct_ratio is None
