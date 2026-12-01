import { useState } from "react"
import { Button } from "@/components/ui/button"

type Review = "pending"|"confirmed"|"rejected"
export type EditableDraft = {
 concepts: {concept_id:string;label:string;description:string}[]
 mappings: {field_id:string;concept_id:string|null;description:string}[]
 relations: {subject:string;predicate:string;object:string}[]
 rules: {concept_id:string;description:string}[]
}
export type EditPayload = {draft:EditableDraft;reviews:Record<string,Review>;business_names:Record<string,string>}
type Props = {draft:EditableDraft;fields:{field_id:string;name:string;physical_type:string;examples?:(string|number|boolean)[]}[];reviews?:Record<string,Review>;businessNames?:Record<string,string>;busy:boolean;onSave:(value:EditPayload)=>void}
const control="rounded border bg-background px-2 py-1 text-sm w-full"
export function OntologyEditor({draft,fields,reviews,businessNames,busy,onSave}:Props){
 const [value,setValue]=useState<EditPayload>(()=>({draft,reviews:Object.fromEntries(fields.map(f=>[f.field_id,reviews?.[f.field_id]??"pending"])),business_names:Object.fromEntries(fields.map(f=>[f.field_id,businessNames?.[f.field_id]??draft.concepts.find(c=>c.concept_id===draft.mappings.find(m=>m.field_id===f.field_id)?.concept_id)?.label??""]))}))
 const [tab,setTab]=useState("fields")
 const [search,setSearch]=useState("")
 const [filter,setFilter]=useState("all")
 const [error,setError]=useState("")
 const d=value.draft
 const resetReviews=()=>Object.fromEntries(fields.map(f=>[f.field_id,"pending" as Review]))
 const changeDraft=(next:EditableDraft)=>setValue(v=>({...v,draft:next,reviews:resetReviews()}))
 const updateField=(id:string,patch:Partial<EditableDraft["mappings"][number]>,name?:string)=>setValue(v=>({...v,draft:{...v.draft,mappings:v.draft.mappings.map(m=>m.field_id===id?{...m,...patch}:m)},business_names:name===undefined?v.business_names:{...v.business_names,[id]:name},reviews:{...v.reviews,[id]:"pending"}}))
 const valid=(id:string)=>!!value.business_names[id]?.trim()&&d.mappings.some(m=>m.field_id===id&&m.concept_id&&m.description.trim())
 const visible=fields.filter(f=>(filter==="all"||value.reviews[f.field_id]===filter)&&(f.name+" "+value.business_names[f.field_id]).toLowerCase().includes(search.toLowerCase()))
 const conceptOptions=<>{d.concepts.map(c=><option key={c.concept_id} value={c.concept_id}>{c.label}</option>)}</>
 const review=(id:string,status:Review)=>setValue(v=>({...v,reviews:{...v.reviews,[id]:status}}))
 const confirmed=Object.values(value.reviews).filter(s=>s==="confirmed").length
 return <section className="rounded-lg border p-4 space-y-4">
 <div className="flex flex-wrap justify-between items-center gap-2"><h3 className="font-semibold">本体编辑与审核</h3><span className="text-sm">已确认 {confirmed} / {fields.length} · 已拒绝 {Object.values(value.reviews).filter(s=>s==="rejected").length}</span><Button disabled={busy} onClick={()=>onSave(value)}>{busy?"保存中…":"保存编辑与审核"}</Button></div>
 <p className="text-xs text-muted-foreground">修改概念、关系或规则后，字段审核状态重置为待审核。保存只覆盖当前草案。</p>
 <fieldset disabled={busy} className="space-y-3">
 <div className="flex flex-wrap gap-2">{[["fields","字段审核"],["concepts","概念"],["relations","关系"],["rules","规则"]].map(([id,label])=><Button key={id} variant={tab===id?"default":"outline"} onClick={()=>{setTab(id!);setError("")}}>{label}</Button>)}</div>
 {error&&<p role="alert" className="text-destructive text-sm">{error}</p>}
 {tab==="fields"&&<>
 <div className="flex flex-wrap gap-2"><input className="rounded border bg-background p-2 text-sm" placeholder="搜索字段或业务名称" value={search} onChange={e=>setSearch(e.target.value)}/><select className="rounded border bg-background p-2 text-sm" value={filter} onChange={e=>setFilter(e.target.value)}><option value="all">全部</option><option value="pending">待审核</option><option value="confirmed">已确认</option><option value="rejected">已拒绝</option></select><Button variant="outline" onClick={()=>{if(window.confirm("确认当前筛选中语义完整的待审核字段？"))setValue(v=>({...v,reviews:{...v.reviews,...Object.fromEntries(visible.filter(f=>valid(f.field_id)&&v.reviews[f.field_id]==="pending").map(f=>[f.field_id,"confirmed" as Review]))}}))}}>批量确认待审核</Button></div>
 <div className="space-y-2 max-h-[650px] overflow-auto">{visible.map(f=>{const m=d.mappings.find(x=>x.field_id===f.field_id);return <div key={f.field_id} className="rounded border p-3 space-y-2"><div className="flex justify-between text-sm"><strong>{f.name} · {f.physical_type}</strong><span>{{pending:"待审核",confirmed:"已确认",rejected:"已拒绝"}[value.reviews[f.field_id]??"pending"]}</span></div><p className="text-xs text-muted-foreground">{f.examples?.map(String).join(" · ")}</p><div className="grid md:grid-cols-2 gap-2"><label className="text-xs">业务名称<input className={control} value={value.business_names[f.field_id]??""} onChange={e=>updateField(f.field_id,{},e.target.value)}/></label><label className="text-xs">所属概念<select className={control} value={m?.concept_id??""} onChange={e=>updateField(f.field_id,{concept_id:e.target.value||null})}><option value="">未确定</option>{conceptOptions}</select></label></div><label className="text-xs block">语义定义<textarea className={control} value={m?.description??""} onChange={e=>updateField(f.field_id,{description:e.target.value})}/></label><div className="flex gap-2"><Button size="sm" disabled={!valid(f.field_id)||busy} onClick={()=>review(f.field_id,"confirmed")}>确认</Button><Button size="sm" variant="outline" onClick={()=>review(f.field_id,"rejected")}>拒绝</Button><Button size="sm" variant="outline" onClick={()=>review(f.field_id,"pending")}>待审核</Button></div></div>})}</div></>}
 {tab==="concepts"&&<><Button variant="outline" onClick={()=>changeDraft({...d,concepts:[...d.concepts,{concept_id:crypto.randomUUID(),label:"新概念",description:"待补充"}]})}>新增概念</Button>{d.concepts.map((c,i)=><div key={c.concept_id} className="border rounded p-2 space-y-2"><input aria-label="概念名称" className={control} value={c.label} onChange={e=>changeDraft({...d,concepts:d.concepts.map((x,j)=>j===i?{...x,label:e.target.value}:x)})}/><textarea aria-label="概念定义" className={control} value={c.description} onChange={e=>changeDraft({...d,concepts:d.concepts.map((x,j)=>j===i?{...x,description:e.target.value}:x)})}/><Button variant="outline" size="sm" onClick={()=>{if(d.mappings.some(m=>m.concept_id===c.concept_id)||d.relations.some(r=>r.subject===c.concept_id||r.object===c.concept_id)||d.rules.some(r=>r.concept_id===c.concept_id)){setError("该概念仍被引用，请先解除引用");return}setError("");changeDraft({...d,concepts:d.concepts.filter((_,j)=>j!==i)})}}>删除</Button></div>)}</>}
 {tab==="relations"&&<><Button variant="outline" disabled={!d.concepts.length} onClick={()=>{const id=d.concepts[0]?.concept_id;if(id)changeDraft({...d,relations:[...d.relations,{subject:id,predicate:"关联",object:id}]})}}>新增关系</Button>{d.relations.map((r,i)=><div key={i} className="grid md:grid-cols-4 gap-2"><select aria-label="起点" className={control} value={r.subject} onChange={e=>changeDraft({...d,relations:d.relations.map((x,j)=>j===i?{...x,subject:e.target.value}:x)})}>{conceptOptions}</select><input aria-label="关系名称" className={control} value={r.predicate} onChange={e=>changeDraft({...d,relations:d.relations.map((x,j)=>j===i?{...x,predicate:e.target.value}:x)})}/><select aria-label="终点" className={control} value={r.object} onChange={e=>changeDraft({...d,relations:d.relations.map((x,j)=>j===i?{...x,object:e.target.value}:x)})}>{conceptOptions}</select><Button variant="outline" onClick={()=>changeDraft({...d,relations:d.relations.filter((_,j)=>j!==i)})}>删除</Button></div>)}</>}
 {tab==="rules"&&<><Button variant="outline" disabled={!d.concepts.length} onClick={()=>{const id=d.concepts[0]?.concept_id;if(id)changeDraft({...d,rules:[...d.rules,{concept_id:id,description:"待补充"}]})}}>新增规则</Button>{d.rules.map((r,i)=><div key={i} className="border rounded p-2 space-y-2"><select aria-label="规则概念" className={control} value={r.concept_id} onChange={e=>changeDraft({...d,rules:d.rules.map((x,j)=>j===i?{...x,concept_id:e.target.value}:x)})}>{conceptOptions}</select><textarea aria-label="规则定义" className={control} value={r.description} onChange={e=>changeDraft({...d,rules:d.rules.map((x,j)=>j===i?{...x,description:e.target.value}:x)})}/><Button variant="outline" size="sm" onClick={()=>changeDraft({...d,rules:d.rules.filter((_,j)=>j!==i)})}>删除</Button></div>)}</>}
 </fieldset></section>
}
