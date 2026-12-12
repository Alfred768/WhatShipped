// Exercise the bundled meeting copy in a simulated DOM. Only run this on a trusted local build.
import {parseHTML} from 'linkedom'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'

const html=readFileSync("WhatShipped.html","utf-8")
const {document,window}=parseHTML(html)
Object.assign(globalThis,{document,window,HTMLElement:window.HTMLElement,HTMLIFrameElement:window.HTMLIFrameElement})
const state=new Map()
global.localStorage={getItem:k=>state.get(k),setItem:(k,v)=>state.set(k,v)}
window.HTMLElement.prototype.showModal=function(){this.setAttribute("open","")}
window.HTMLElement.prototype.select=function(){}
const wait=()=>new Promise(r=>setTimeout(r,80))
const $=q=>document.querySelector(q)
const $$=q=>[...document.querySelectorAll(q)]
const press=async el=>{if(!el)throw Error("Missing UI control");el.click();await wait()}
const action=async text=>press($$('button').find(el=>el.textContent.trim().startsWith(text)))
const run=async()=>{
  const bundle=$$('script').at(-1).textContent
  new Function(bundle)()
  await wait()
  console.log($('h1').textContent,$$('.meta')[0].textContent,$('.brief p').textContent)
  assert.equal($$('article').length,5)
  await press($('article h3 button'))
  assert.equal($$('dialog section.excerpt').length,2)
  assert.ok($$('pre .cited').length >= 2)
  assert.ok($$('dialog a').some(a=>a.href.includes('/pull/2')))
  assert.ok($$('dialog a').some(a=>a.href.includes('/pull/8')))
  assert.ok($$('dialog a').some(a=>a.href.includes('/blob/')&&a.href.includes('#L')))
  await press($('[aria-label="Close"]'))
  await action('Reject')
  assert.match($('.brief p').textContent,/rejected link/)
  assert.ok([...state.values()].some(s=>s.includes('reject')))
  await action('Rebuild')
  assert.ok($('.undo'))
  assert.match($('.decision').textContent,/Rejected/)
  assert.equal($$('article').length,5)
  await action('Copy report')
  const copy=$('textarea').value||$('textarea').defaultValue
  assert.match(copy,/Other contributions/)
  assert.match(copy,/pull\/8/)
  await press($('[aria-label="Close"]'))
  await action('Undo')
  await action('Confirm')
  await press($('.milestone'))
  assert.equal($$('article').length,3)
  await action('Show all')
  await press($('.tools button'))
  await press($$('.option')[1])
  assert.equal($$('article').length,0)
  await press($('.tools button'))
  await press($$('.option')[0])
  assert.equal($$('article').length,5)
  assert.match($('.decision').textContent,/Confirmed/)
  await action('Undo')
  await press($('[aria-label="Report details"]'))
  assert.equal($$('section.proof').length,2)
  console.log('PASS • evidence, reject, rebuild, copy fallback, undo, confirm, filter, change period and verification')
}
run().then(()=>process.exit(0)).catch(e=>{console.error(e);process.exit(1)})
