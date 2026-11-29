export function ConstraintResult({violations}:{violations:string[]}){
 return violations.length?<div className="space-y-1 text-xs text-destructive"><p>约束冲突</p>{violations.map((v,i)=><p key={i}>{v}</p>)}</div>:<p className="text-xs text-muted-foreground">当前候选未检测到约束冲突</p>
}
