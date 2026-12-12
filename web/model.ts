export type Decision = "confirm"|"reject"|"undo"
export type Change={id:string;sha:string;origin?:string;date:string;subject:string;author:string;item:string;note:string;
  goal:string;lines:number;links:{kind:string;title:string;url:string;number:number}[];
  clips:{path:string;start:number;end:number;text:string;sha:string;url:string}[]}
export type Card={key:string;title:string;body:string;members:string[];changes:string[];authors:string[];goal:string;candidate:string;why?:string}
export type Goal={id:string;name:string;criterion:string;result:string|null;status:string;reason:string;delta:string;check:string}
export type Report={id:string;repo:string;head:string|null;start:string;end:string;created:string;cards:Card[];changes:Change[];
  observations:{id:string;change:string;quote:string;clip:number;summary:string}[];
  decisions:Record<string,Decision>;goals:Goal[];mode:string;warnings:string[];
  checks:{sha?:string;at?:string;results?:Record<string,string>};usage:{calls:number;seconds:number;cache_hits:number;prompt_eval_count:number;eval_count:number}}
export function category(r:Report,c:Card){
  if(c.goal)return c.goal
  const choice=r.decisions[c.key]
  if(!c.candidate||choice==="reject")return "other"
  return choice==="confirm"?c.candidate:"pending"
}
export const nameOf=(r:Report,key:string)=>r.goals.find(g=>g.id===key)?.name??(key==="other"?"Other contributions":"Awaiting review")
export const evidence=(r:Report,c:Card)=>r.changes.filter(x=>c.changes.includes(x.id))
export const when=(date:string)=>new Date(date).toLocaleDateString("en-US",{timeZone:"UTC",month:"short",day:"numeric",year:"numeric"})
export const period=(r:Report)=>when(r.start).replace(/, \d+$/,"")+" – "+when(r.end)
export function localDecision(r:Report,key:string,action:Decision):Report{
  if(!r.cards.some(c=>c.key===key && c.candidate))throw Error("Suggestion no longer exists.")
  const decisions={...r.decisions}
  if(action==="undo")delete decisions[key]
  else decisions[key]=action
  return {...r,decisions}
}
export function summary(r:Report){
  const main=r.cards.filter(c=>!["other","pending"].includes(category(r,c)))
  const pending=r.cards.filter(c=>category(r,c)==="pending").length
  const rejected=r.cards.filter(c=>r.decisions[c.key]==="reject").length
  if(!r.cards.length)return "No reportable changes were found in this period."
  const sentence=main.length?main.slice(0,2).map(c=>c.title.replace(/[.!?]$/,"")+".").join(" "):"Work is recorded without confirmed milestone links."
  if(pending)return sentence+" "+pending+" suggested "+(pending===1?"link needs":"links need")+" review."
  if(rejected)return sentence+" "+rejected+" rejected "+(rejected===1?"link was":"links were")+" moved to Other contributions."
  return sentence+" "+main.length+" updates linked to milestones."
}
export function exportText(r:Report){
  const lines=["WhatShipped · "+period(r)+" UTC",r.repo+" · "+r.mode,summary(r),""]
  for(const c of r.cards){
    const changes=evidence(r,c)
    const merged=changes.length>0&&changes.every(x=>x.links.some(l=>l.kind==="Pull request"))
    lines.push(nameOf(r,category(r,c))+" · "+(merged?"Merged":"In code")+" · "+c.authors.join(", "),c.title,c.body)
    if(category(r,c)==="pending")lines.push("Suggested milestone · "+nameOf(r,c.candidate)+" · "+(c.why||"Review required"))
    for(const x of changes){
      const clips=x.clips.map(s=>s.url||s.sha.slice(0,12)+" "+s.path+"#L"+s.start+"-L"+s.end)
      lines.push(...clips,...x.links.map(l=>l.url))
    }
    lines.push("")
  }
  for(const g of r.goals)lines.push(g.name+" · "+g.status+" · "+g.delta+" · "+g.reason)
  if(r.changes.some(x=>x.origin))lines.push("Gaoyi Wu defined the product and acceptance criteria. Codex implemented the original six changes.")
  lines.push("", "Main at "+(r.head||"unknown")+". Selected excerpts only. Production release unconfirmed.",...r.warnings)
  return lines.join("\n")
}
