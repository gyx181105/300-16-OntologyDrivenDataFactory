"""USTS 启发式证据融合；评分不是校准概率。"""
from odge.profiling.models import FieldProfile
from .type_system import SemanticType as T

FUSION_VERSION = "1.0.0"

def fuse(field: FieldProfile, kind: T, *, lexical: float, pattern: float,
         physical: float, contextual: float) -> tuple[float,dict[str,float]]:
    # 形态与有效性属于同一证据组，不重复累加。
    valid=field.statistics.valid_temporal_ratio
    effective=pattern
    if kind in {T.DATE,T.BIRTH_DATE,T.ADMISSION_TIME} and valid is not None:
        effective=min(pattern,valid)
    n=max(0,field.statistics.sample_count-field.statistics.null_count)
    reliability=min(1.0,n/3)
    effective*=reliability
    score=.65*lexical+.20*physical+.10*effective+.05*contextual
    # 无名称支持时，至少三个非空样本才允许强模式独立触发候选。
    if not lexical and effective>=.95 and physical:
        score=max(score,.65)
    physical_conflict=float(not physical and field.inferred_type!="unknown")
    if physical_conflict:
        score=min(score,.49)
    # 明确时间名称也不能覆盖已观测的完全无效日期数据。
    conflict=float(kind in {T.DATE,T.BIRTH_DATE,T.ADMISSION_TIME}
                   and n>0 and valid==0 and field.patterns.get('iso_date_shape',0)>0)
    if conflict:
        score=min(score,.49)
    return score,{"effective_pattern":effective,"sample_reliability":reliability,
                  "temporal_conflict":conflict,"physical_conflict":physical_conflict}
