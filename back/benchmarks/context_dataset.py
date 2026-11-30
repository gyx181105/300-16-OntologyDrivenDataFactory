
"""
ODGE 多表上下文消歧开发评测集。

本模块只生成合成数据。

评测目标：
同名字段在不同业务表中的语义区分。

注意：
1. 评测标签只用于最终指标计算。
2. 标签不得进入模型输入。
3. 只评价明确指定的目标字段。
4. 其他字段只作为上下文。
5. 不读取真实医院数据库。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class TargetLabel:
    """目标字段人工定义标签。"""

    ordinal: int

    semantic: str

    concept_id: str | None


@dataclass(frozen=True)
class ContextTable:
    """单张合成测试表。"""

    name: str

    fields: tuple[str, ...]

    rows: tuple[tuple[str, ...], ...]

    targets: tuple[TargetLabel, ...]


def build_context_tables():
    """生成固定的多表开发测试集。"""

    count = 40

    return [

        # 场景1：患者主索引。
        ContextTable(
            name="patient_master",

            fields=(
                "ID",
                "NAME",
                "GENDER",
                "BIRTH_DATE",
                "PHONE",
            ),

            rows=tuple(
                (
                    f"P{i:05d}",
                    f"SyntheticPerson{i}",
                    "M" if i % 2 else "F",
                    "1980-01-01",
                    f"TEST_PHONE_{i}",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "person_identifier",
                    "medical.patient_id",
                ),

                TargetLabel(
                    1,
                    "person_name",
                    None,
                ),
            ),
        ),

        # 场景2：通用检验结果。
        # VALUE 可以识别为检验测量值，
        # 但不能直接等价于 AFP 数值。
        ContextTable(
            name="lab_result",

            fields=(
                "ID",
                "PATIENT_ID",
                "TEST_CODE",
                "TEST_NAME",
                "VALUE",
                "UNIT",
            ),

            rows=tuple(
                (
                    f"L{i:05d}",
                    f"P{i:05d}",
                    f"T{i % 4}",
                    f"SyntheticTest{i % 4}",
                    str(10 + i / 10),
                    "unit",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "identifier",
                    None,
                ),

                TargetLabel(
                    4,
                    "lab_measurement",
                    None,
                ),
            ),
        ),

        # 场景3：住院登记。
        ContextTable(
            name="hospital_admission",

            fields=(
                "ID",
                "PATIENT_ID",
                "WARD",
                "BED",
                "TIME",
            ),

            rows=tuple(
                (
                    f"A{i:05d}",
                    f"P{i:05d}",
                    f"W{i % 3}",
                    f"B{i % 10}",
                    f"2026-01-{i % 28 + 1:02d}",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "identifier",
                    None,
                ),

                TargetLabel(
                    4,
                    "admission_time",
                    "medical.admission",
                ),
            ),
        ),

        # 场景4：出院登记。
        # 与住院表中的 TIME 构成对照。
        ContextTable(
            name="hospital_discharge",

            fields=(
                "ID",
                "PATIENT_ID",
                "DISCHARGE_STATUS",
                "TIME",
            ),

            rows=tuple(
                (
                    f"D{i:05d}",
                    f"P{i:05d}",
                    "completed",
                    f"2026-02-{i % 28 + 1:02d}",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "identifier",
                    None,
                ),

                TargetLabel(
                    3,
                    "date",
                    None,
                ),
            ),
        ),

        # 场景5：AFP 专项检验。
        # 表名和业务字段共同提供具体指标证据。
        ContextTable(
            name="afp_lab_result",

            fields=(
                "PATIENT_ID",
                "AFP_TEST_DATE",
                "VALUE",
                "AFP_UNIT",
                "AFP_STATUS",
            ),

            rows=tuple(
                (
                    f"P{i:05d}",
                    "2026-03-01",
                    str(12 + i / 10),
                    "ng/mL",
                    "completed",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    2,
                    "lab_measurement",
                    "medical.afp",
                ),

                TargetLabel(
                    4,
                    "category",
                    None,
                ),
            ),
        ),

        # 场景6：费用订单。
        # VALUE 不再表示检验指标。
        ContextTable(
            name="billing_order",

            fields=(
                "ID",
                "PATIENT_ID",
                "CURRENCY",
                "VALUE",
                "PAYMENT_STATUS",
            ),

            rows=tuple(
                (
                    f"O{i:05d}",
                    f"P{i:05d}",
                    "CNY",
                    str(100 + i * 2.5),
                    "paid",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "identifier",
                    None,
                ),

                TargetLabel(
                    3,
                    "amount",
                    None,
                ),
            ),
        ),

        # 场景7：设备登记。
        # 高唯一性的 ID 不代表患者编号。
        ContextTable(
            name="equipment_registry",

            fields=(
                "ID",
                "DEVICE_MODEL",
                "SERIAL_NUMBER",
                "STATUS",
            ),

            rows=tuple(
                (
                    f"E{i:05d}",
                    f"MODEL{i % 3}",
                    f"SN{i:05d}",
                    "active",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "identifier",
                    None,
                ),

                TargetLabel(
                    3,
                    "category",
                    None,
                ),
            ),
        ),

        # 场景8：无法确定业务含义的历史表。
        # 不应为了提高覆盖率强行映射。
        ContextTable(
            name="legacy_table",

            fields=(
                "F001",
                "F002",
                "F003",
            ),

            rows=tuple(
                (
                    f"X{i:05d}",
                    f"Y{i:05d}",
                    f"Z{i:05d}",
                )

                for i in range(count)
            ),

            targets=(
                TargetLabel(
                    0,
                    "unknown",
                    None,
                ),

                TargetLabel(
                    1,
                    "unknown",
                    None,
                ),
            ),
        ),
    ]
