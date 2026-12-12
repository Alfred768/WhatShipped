import {test} from 'node:test'
import assert from 'node:assert/strict'
import {category,exportText,localDecision,summary} from '../web/model.ts'

const card={key:"k",candidate:"M1",goal:"",authors:["Test"],title:"Export report",body:"Review this change.",changes:["x"]}
const report={repo:"Fixture",head:"abc",start:"2026-12-07",end:"2026-12-12",cards:[card],decisions:{},
 mode:"Test",goals:[{id:"M1",name:"Traceability",status:"Needs attention",delta:"First snapshot",reason:"Missing test"}],
 changes:[{id:"x",clips:[{url:"https://example.org/blob/abc/example#L1"}],links:[]}],warnings:[]}

test("a rejected association preserves the contribution in a qualified copied report",()=>{
 const after=localDecision(report,"k","reject")
 assert.equal(category(report,card),"pending")
 assert.equal(category(after,card),"other")
 assert.match(summary(after),/rejected/)
 const text=exportText(after)
 for(const phrase of ["Other contributions","Export report","example#L1","Missing test","Production release unconfirmed"])assert.ok(text.includes(phrase))
})
test("confirm and undo are reversible without changing proof",()=>{
 const after=localDecision(report,"k","confirm")
 assert.equal(category(after,card),"M1")
 assert.equal(category(localDecision(after,"k","undo"),card),"pending")
 assert.deepEqual(report.goals,after.goals)
 assert.throws(()=>localDecision(report,"missing","reject"))
})
test("empty period has no invented work",()=>{
 assert.match(summary({...report,cards:[]}),/No reportable changes/)
})
