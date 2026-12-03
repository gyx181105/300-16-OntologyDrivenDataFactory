import pyarrow as pa

from odge.course.wide_row import configuration, list_entities, project_entity


def _baseline_like_table():
    return pa.table({
        "patient_sn": ["f46d1c8eecdd2a035fc8e79a521a55c5"],
        "本人姓名": ["***"],
        "基线_性别": ["女"],
        "主诊断": ["肝部继发性恶性肿瘤"],
        "就诊/入院日期": ["2018-01-23 15:41:19"],
        "就诊类型": ["住院"],
        "诊断日期": ["2018-01-23 15:41:19"],
        "诊断名称": ["肝血管瘤"],
        "开立时间": ["2018-01-23 16:00:13"],
        "检验套餐名称": ["肝功14项"],
        "检验日期": ["2018-01-24 00:00:00"],
        "检验项目名称(归一)": ["缺血修饰白蛋白(IMA)-静脉血"],
        "检验定量结果": ["61.3"],
        "检验定量结果单位": ["U/ml"],
        "检查日期": ["2018-01-24 09:26:25"],
        "检查名称(归一)": ["胸部X线检查"],
        "检查结论": ["左侧肋膈角少许胸膜反应，随诊复查。"],
        "手术开始时间": ["2018-01-25 09:40:00"],
        "手术结束时间": ["2018-01-25 13:50:00"],
        "手术名称": ["剖腹探查+肝癌切除"],
        "检查日期_2": ["2018-01-26 00:00:00"],
        "检查名称": ["普通活检"],
        "病理结论": ["（肝）未见转移癌。"],
        "死亡时间": ["NA"],
        "死亡或末次就诊随访时间": ["2025-06-16 10:06:27"],
        "末次就诊类型": ["门诊"],
        "末次(门诊/出院)诊断": ["结肠恶性肿瘤术后复查"],
    })


def test_configuration_prefers_patient_sn():
    cfg = configuration(_baseline_like_table())
    assert cfg["entity_column"] == "patient_sn"
    assert cfg["row_count"] == 1
    assert any("检验日期" in c for c in cfg["date_columns"])


def test_project_entity_builds_dated_events_and_states():
    table = _baseline_like_table()
    out = project_entity(table, "patient_sn", "f46d1c8eecdd2a035fc8e79a521a55c5")
    dates = [e["date"] for e in out["events"]]
    assert "2018-01-23" in dates
    assert "2018-01-24" in dates
    assert "2018-01-25" in dates
    assert "2025-06-16" in dates
    kinds = {e["kind"] for e in out["events"]}
    assert "lab" in kinds
    assert "surgery" in kinds
    assert "followup" in kinds
    assert "death" not in kinds  # NA filtered
    lab = next(e for e in out["events"] if e["kind"] == "lab")
    assert "61.3" in lab["title"]
    assert out["states"]
    assert out["states"][0]["state"] == "admitted"
    assert any(s["state"] == "operated" for s in out["states"])


def test_list_entities_search():
    table = _baseline_like_table()
    got = list_entities(table, "patient_sn", search="f46d1c", offset=0, limit=10)
    assert got["total"] == 1
    assert got["items"][0].startswith("f46d1c")


def test_english_physical_headers_from_baseline_import():
    """Import picks English header row; dates look like 1/23/2018 15:41."""
    table = pa.table({
        "patient_sn": ["f46d1c8eecdd2a035fc8e79a521a55c5"],
        "gender": ["女"],
        "main_diagnosis": ["肝部继发性恶性肿瘤"],
        "visit_date": ["1/23/2018 15:41"],
        "visit_type": ["住院"],
        "diagnosis_date": ["1/23/2018 15:41"],
        "disease_name": ["肝血管瘤"],
        "prescribed_time": ["1/23/2018 16:00"],
        "item_chinese_name": ["肝功14项"],
        "test_time": ["1/24/2018 0:00"],
        "item_name": ["缺血修饰白蛋白(IMA)-静脉血"],
        "test_result": ["61.3"],
        "unit": ["U/ml"],
        "exam_date": ["1/24/2018 9:26"],
        "exam_name": ["胸部X线检查"],
        "exam_conclusion": ["左侧肋膈角少许胸膜反应"],
        "surgery_start_datetime": ["1/25/2018 9:40"],
        "surgical_name": ["剖腹探查+肝癌切除"],
        "exam_date_2": ["1/26/2018 0:00"],
        "exam_name_2": ["普通活检"],
        "imaging_conclusion": ["未见转移癌"],
        "death_time": ["NA"],
        "death_or_last_visit_date": ["6/16/2025 10:06"],
        "last_visit_type": ["门诊"],
        "last_diagnosis": ["结肠恶性肿瘤术后复查"],
    })
    out = project_entity(table, "patient_sn", "f46d1c8eecdd2a035fc8e79a521a55c5")
    assert out["summary"]["event_count"] >= 5
    assert any(e["kind"] == "lab" and "61.3" in e["title"] for e in out["events"])
    assert any(e["kind"] == "surgery" for e in out["events"])
    assert any(e["kind"] == "followup" for e in out["events"])
    assert any(e["date_column"] == "test_time" for e in out["events"])
