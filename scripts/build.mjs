import {build} from 'esbuild'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
const result=await build({entryPoints:['web/app.tsx'],bundle:true,write:false,minify:true,format:'iife',target:'es2020',legalComments:'inline',define:{'process.env.NODE_ENV':'"production"'}})
const licenses=['react','react-dom','scheduler','@phosphor-icons/react'].map(name=>
  name+'\n'+readFileSync('node_modules/'+name+'/LICENSE','utf8')
).join('\n').replace(/--/g,'—')
const css=readFileSync('web/style.css','utf8')
const js=result.outputFiles[0].text.replace(/<\/script/gi,'<\\/script')
mkdirSync('dist',{recursive:true})
writeFileSync('dist/index.html',`<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>WhatShipped · Weekly delivery report</title><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><style>${css}</style></head>
<!-- Third-party notices
${licenses}
-->
<body><div id="app"></div><noscript>Enable JavaScript to open this report.</noscript>
<script id="snapshots" type="application/json">[]</script><script>${js}</script></body></html>`)

