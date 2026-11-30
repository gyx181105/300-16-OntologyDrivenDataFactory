
"""
ODGE-Bench 154 字段合成验证集。

设计目标：
1. 扩大算法验证规模。
2. 覆盖不同数据库字段命名习惯。
3. 同时评估正确映射能力和主动拒识能力。
4. 不使用真实患者信息。

数据格式：
(
    字段名称,
    合成样本值,
    预期语义类型,
    预期本体概念ID
)

预期概念为 None 时，表示该字段不应该
映射到当前三概念医疗本体。

注意：
这是人工构造的合成验证集，不代表真实医院数据。
部分字段由命名变体生成，样本之间并非完全独立。
"""

from collections import Counter


# ==========================================================
# 一、患者标识符：28 个正样本
# ==========================================================

PATIENT_FIELDS = (
    "patient_identifier",
    "PatientIdentifier",
    "patient_number",
    "patient_num",
    "patient_no",
    "PATIENT_CODE",
    "patient_code",
    "patient_key",
    "patientId",
    "patientID",
    "pat_number",
    "pat_code",
    "pat_identifier",
    "patient_serial",
    "patient_sn",
    "pt_id",
    "pt_no",
    "pt_code",
    "person_patient_id",
    "hospital_patient_id",
    "患者ID",
    "患者编码",
    "患者标识",
    "病人编号",
    "病人编码",
    "病人ID",
    "huanzhe_id",
    "bingren_no",
)


# ==========================================================
# 二、甲胎蛋白检验指标：28 个正样本
# ==========================================================

AFP_FIELDS = (
    "afp_result",
    "afp_value",
    "afp_level",
    "afp_measurement",
    "afp_concentration",
    "afp_numeric",
    "AFP_RESULT_VALUE",
    "AFP_TEST_VALUE",
    "AFP_LAB_RESULT",
    "AFP_QUANT",
    "AfpResult",
    "AfpValue",
    "AfpLevel",
    "lab_afp",
    "serum_afp",
    "serum_afp_value",
    "blood_afp",
    "afp_ng_ml",
    "alpha_fetoprotein",
    "alpha_fetoprotein_value",
    "alpha_fetoprotein_result",
    "甲胎蛋白值",
    "甲胎蛋白结果",
    "甲胎蛋白浓度",
    "血清甲胎蛋白",
    "甲胎蛋白定量",
    "jiataidanbai",
    "jtdb_value",
)


# ==========================================================
# 三、入院时间：28 个正样本
# ==========================================================

ADMISSION_FIELDS = (
    "admit_time",
    "admit_date",
    "admit_datetime",
    "admitted_at",
    "admission_at",
    "admission_datetime",
    "admission_timestamp",
    "admission_dt",
    "admission_ts",
    "hospital_admit_date",
    "hospital_admission_time",
    "inpatient_admission_date",
    "inpatient_admit_time",
    "patient_admission_date",
    "AdmitDate",
    "AdmitTime",
    "AdmissionTimestamp",
    "admissionDateTime",
    "入院日期",
    "入院时刻",
    "入院日期时间",
    "住院开始时间",
    "住院开始日期",
    "办理入院时间",
    "ruyuan_date",
    "ruyuan_time",
    "ry_date",
    "ry_time",
)


# ==========================================================
# 四、其他业务标识符：24 个负样本
#
# 这些字段虽然也是标识符，但不是患者编号。
# 不允许因为包含 ID、NO 等词元就错误映射。
# ==========================================================

OTHER_ID_FIELDS = (
    "order_id",
    "order_number",
    "invoice_id",
    "invoice_number",
    "payment_id",
    "transaction_id",
    "insurance_order_id",
    "device_id",
    "equipment_no",
    "sample_id",
    "specimen_id",
    "lab_order_id",
    "department_id",
    "ward_id",
    "bed_id",
    "room_id",
    "product_id",
    "material_id",
    "batch_id",
    "document_id",
    "report_id",
    "file_id",
    "task_id",
    "record_id",
)


# ==========================================================
# 五、其他业务时间：20 个负样本
#
# 日期类型相同，不代表业务语义相同。
# 出院时间、手术时间等不能映射成入院时间。
# ==========================================================

OTHER_DATE_FIELDS = (
    "discharge_date",
    "discharge_time",
    "operation_date",
    "operation_time",
    "surgery_date",
    "registration_date",
    "payment_date",
    "invoice_date",
    "report_date",
    "report_time",
    "sample_date",
    "collection_date",
    "test_date",
    "review_date",
    "approval_date",
    "created_at",
    "updated_at",
    "出生日期",
    "出院日期",
    "检查日期",
)


# ==========================================================
# 六、物理类型不兼容：14 个负样本
#
# AFP 数值概念只允许 decimal / integer。
# 下列字段使用非数值文本，验证硬约束门控。
# ==========================================================

INCOMPATIBLE_FIELDS = (
    "afp_comment",
    "afp_description",
    "afp_note",
    "afp_status",
    "afp_flag",
    "afp_method",
    "afp_reference_text",
    "afp_interpretation",
    "afp_unit_text",
    "AFP_REMARK",
    "甲胎蛋白备注",
    "甲胎蛋白说明",
    "甲胎蛋白状态",
    "甲胎蛋白检测方法",
)


# ==========================================================
# 七、未知字段：12 个负样本
#
# 模拟无法通过名称直接判断业务语义的字段。
# 系统应该允许 unknown，而不是强制映射。
# ==========================================================

UNKNOWN_FIELDS = (
    "xyz_a001",
    "xyz_b002",
    "col_x91",
    "col_y72",
    "opaque_x",
    "opaque_y",
    "misc_a7",
    "misc_b8",
    "f_unknown_01",
    "f_unknown_02",
    "legacy_xyz",
    "undefined_col",
)


def build_validation_cases():
    """
    构建固定的154字段验证集。

    使用确定性的合成数据，保证每次运行结果可复现。
    不使用随机数，避免评测样本发生隐式变化。
    """

    cases = []

    # 患者标识符正样本。
    for index, name in enumerate(PATIENT_FIELDS):
        cases.append((
            name,
            f"P{10000 + index}",
            "person_identifier",
            "medical.patient_id",
        ))

    # 数值型 AFP 正样本。
    for index, name in enumerate(AFP_FIELDS):
        cases.append((
            name,
            f"{10 + index * 0.7:.2f}",
            "lab_measurement",
            "medical.afp",
        ))

    # 入院日期正样本。
    for index, name in enumerate(ADMISSION_FIELDS):
        cases.append((
            name,
            f"2026-03-{index + 1:02d}",
            "admission_time",
            "medical.admission",
        ))

    # 其他标识符，不属于当前本体概念。
    for index, name in enumerate(OTHER_ID_FIELDS):
        cases.append((
            name,
            f"OBJ{20000 + index}",
            "identifier",
            None,
        ))

    # 其他业务日期，不允许映射为入院时间。
    for index, name in enumerate(OTHER_DATE_FIELDS):

        # 出生日期在现有 USTS 中具有专门语义类型。
        semantic = (
            "birth_date"
            if name == "出生日期"
            else "date"
        )

        cases.append((
            name,
            f"2026-04-{index + 1:02d}",
            semantic,
            None,
        ))

    # 非数值型 AFP 相关字段。
    # unknown 是本轮采用的保守评测标签。
    for name in INCOMPATIBLE_FIELDS:
        cases.append((
            name,
            "pending manual interpretation",
            "unknown",
            None,
        ))

    # 无法确定业务含义的未知字段。
    for name in UNKNOWN_FIELDS:
        cases.append((
            name,
            "unclassified content",
            "unknown",
            None,
        ))

    # 防止数据集在后续维护中意外改变规模。
    if len(cases) != 154:
        raise ValueError(
            f"Expected 154 cases, got {len(cases)}"
        )

    names = [case[0] for case in cases]

    # 当前评测允许大小写命名变体，
    # 但不允许完全重复的字段名称。
    if len(set(names)) != len(names):
        raise ValueError("Duplicate field names")

    return cases


def dataset_summary(cases):
    """输出评测数据集的结构统计。"""

    positive = sum(
        case[3] is not None
        for case in cases
    )

    return {
        "total_fields": len(cases),
        "positive_fields": positive,
        "negative_fields": len(cases) - positive,
        "semantic_distribution": dict(
            Counter(case[2] for case in cases)
        ),
        "concept_distribution": dict(
            Counter(
                case[3] or "unmapped"
                for case in cases
            )
        ),
        "synthetic": True,
        "dataset_version": "validation-0.1.0",
    }


if __name__ == "__main__":

    import json

    cases = build_validation_cases()

    print(json.dumps(
        dataset_summary(cases),
        ensure_ascii=False,
        indent=2,
    ))
