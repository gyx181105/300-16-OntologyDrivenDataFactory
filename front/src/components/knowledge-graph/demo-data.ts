import type { KgEdge, KgNode } from "./types";

/** 预览样例：圆环实体 + 可打开侧栏的关系（示意，非真实医学规范）。 */
const TYPE = {
  doc: { key: "Document", label: "文档", color: "#8B8B8B" },
  concept: { key: "Concept", label: "概念", color: "#5B8DEF" },
  norm: { key: "Norm", label: "规范", color: "#3D9B8F" },
  medium: { key: "Medium", label: "介质", color: "#C4A35A" },
  status: { key: "Status", label: "状态", color: "#E07A5F" },
} as const;

function node(
  id: string,
  name: string,
  t: (typeof TYPE)[keyof typeof TYPE],
  extra: Partial<KgNode> = {},
): KgNode {
  return {
    id,
    name,
    color: t.color,
    type_key: t.key,
    type_label: t.label,
    degree: extra.degree ?? 3,
    ...extra,
  };
}

export const demoNodes: KgNode[] = [
  node("n1", "电子病历应用管理规范(试行)", TYPE.norm, { degree: 8 }),
  node("n2", "住院病历书写内容及要求", TYPE.doc, { degree: 6 }),
  node("n-spec", "病历书写基本规范", TYPE.norm, {
    degree: 18,
    disambiguator: "归档状态",
    type_label: "Untyped",
    names: [
      { name: "病历书写基本规范", sources: 12 },
      { name: "第20、21…项", sources: 3 },
      { name: "病历", sources: 5 },
      { name: "门诊病历书写内容及要求", sources: 2 },
      { name: "住院病历书写内容及要求", sources: 4 },
    ],
  }),
  node("n3", "本规范", TYPE.concept, { degree: 10 }),
  node("n4", "规范", TYPE.concept, { degree: 7 }),
  node("n5", "norm", TYPE.concept, { degree: 4 }),
  node("n6", "storage medium", TYPE.medium, { degree: 3 }),
  node("n7", "医疗机构", TYPE.concept, { degree: 5 }),
  node("n8", "病历资料", TYPE.doc, { degree: 5 }),
  node("n9", "信息系统", TYPE.medium, { degree: 4 }),
  node("n10", "医师", TYPE.concept, { degree: 3 }),
  node("n11", "护理记录", TYPE.doc, { degree: 2 }),
  node("n12", "知情同意书", TYPE.doc, { degree: 2 }),
  node("n-archive", "归档状态", TYPE.status, { degree: 4 }),
  node("n-personal", "个人史", TYPE.concept, { degree: 2 }),
  node("n-time", "记录病历书写完成时间", TYPE.concept, { degree: 2 }),
  node("n-followup", "复诊病历记录", TYPE.concept, { degree: 2 }),
  ...Array.from({ length: 32 }, (_, i) => ({
    id: `p${i}`,
    name: `实体 ${i + 1}`,
    color: "#6a6a6a",
    type_key: "Entity",
    type_label: "实体",
    degree: 1 + (i % 3),
  })),
];

export const demoEdges: KgEdge[] = [
  {
    id: "e-spec-archive",
    source: "n-spec",
    target: "n-archive",
    label: "包含结果",
    predicate: "contains_result",
  },
  {
    id: "e-spec-n1",
    source: "n-spec",
    target: "n1",
    label: "相关",
    predicate: "related",
  },
  {
    id: "e-spec-personal",
    source: "n-spec",
    target: "n-personal",
    label: "包括",
    predicate: "includes",
    as_of: "2017-02-15",
  },
  {
    id: "e-spec-time",
    source: "n-spec",
    target: "n-time",
    label: "应当",
    predicate: "should",
    as_of: "2017-02-15",
  },
  {
    id: "e-spec-followup",
    source: "n-spec",
    target: "n-followup",
    label: "应当包括",
    predicate: "should_include",
    as_of: "2017-02-15",
  },
  { id: "e1", source: "n3", target: "n1", label: "指称", predicate: "refers_to" },
  { id: "e2", source: "n3", target: "n2", label: "涵盖", predicate: "covers" },
  { id: "e3", source: "n4", target: "n1", label: "同义", predicate: "same_as" },
  { id: "e4", source: "n5", target: "n4", label: "译名", predicate: "translates" },
  { id: "e5", source: "n6", target: "n9", label: "承载", predicate: "hosts" },
  { id: "e6", source: "n7", target: "n1", label: "适用", predicate: "applies_to" },
  { id: "e7", source: "n8", target: "n2", label: "包含于", predicate: "part_of" },
  { id: "e8", source: "n10", target: "n2", label: "书写", predicate: "writes" },
  { id: "e9", source: "n11", target: "n8", label: "属于", predicate: "type_of" },
  { id: "e10", source: "n12", target: "n8", label: "属于", predicate: "type_of" },
  { id: "e11", source: "n3", target: "n7", label: "约束", predicate: "constrains" },
  { id: "e12", source: "n1", target: "n9", label: "要求", predicate: "requires" },
  { id: "e13", source: "n2", target: "n10", label: "面向", predicate: "for" },
  {
    id: "e14",
    source: "n8",
    target: "n6",
    label: "存储于",
    predicate: "stored_on",
    derived: true,
  },
  ...Array.from({ length: 24 }, (_, i) => ({
    id: `pe${i}`,
    source: i % 2 === 0 ? "n-spec" : "n1",
    target: `p${i}`,
    label: null as string | null,
    predicate: "mentions",
  })),
  ...Array.from({ length: 10 }, (_, i) => ({
    id: `qe${i}`,
    source: "n2",
    target: `p${i + 20}`,
    label: null as string | null,
    predicate: "related",
  })),
];
