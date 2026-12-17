import {test} from 'node:test';
import assert from 'node:assert/strict';
import worker,{publicURL,config,robotsPolicy,parseHTML,crawl,analyze} from '../worker/index.js';
const valid={url:'https://roofing.example.com',locations:['Plano','Frisco'],services:['Roof Repair'],pairs:[['Plano','Roof Repair'],['Frisco','Roof Repair']],authorized:true,business:'Roof Co',phone:'2145550100'};
const c=config(valid,'atlas.example.com');
test('rejects dangerous URL schemes, credentials, nonstandard ports, IPs, reserved hosts and own origin',()=>{
 for(const bad of ['http://example.com','https://user:pass@example.com','https://example.com:8443','https://127.0.0.1','https://2130706433','https://[::1]','https://abc.local','https://foo.internal','https://atlas.example.com','https://foo.chatgpt.site']){
  assert.throws(()=>publicURL(bad,'atlas.example.com'),Error,bad);
 }
 assert.equal(publicURL('https://www.example.com/a?q=private#y').href,'https://www.example.com/a');
});
test('requires explicit genuine pairs and authorization',()=>{
 assert.throws(()=>config({...valid,authorized:false}));
 assert.throws(()=>config({...valid,pairs:[['Dallas','Roof Repair']]}));
 assert.throws(()=>config({...valid,pairs:[valid.pairs[0],valid.pairs[0]]}));
});
test('robots respects disallow, longest allow, wildcards and own user agent',()=>{
 const policy=robotsPolicy('User-agent: *\nDisallow: /\nUser-agent: LocalSearchAtlas\nDisallow: /private\nAllow: /private/public\nDisallow: /*.pdf$\nCrawl-delay: 2');
 assert.equal(policy.delay,2);
 assert.equal(policy.allows(new URL('https://www.example.com/private/secret')),false);
 assert.equal(policy.allows(new URL('https://www.example.com/private/public')),true);
 assert.equal(policy.allows(new URL('https://www.example.com/public')),true);
 assert.equal(policy.allows(new URL('https://www.example.com/test.pdf')),false);
});
test('extracts title, heading, canonical, robots, structured data, links',()=>{
 const p=parseHTML('<title>Roof Repair Plano</title><h1>Roof Repair</h1><link rel="canonical" href="/plano"><meta name="robots" content="noindex"><script type="application/ld+json">{"@type":"LocalBusiness","name":"Roof Co","telephone":"123"}</script><a href="/other">link</a>', 'https://roofing.example.com/plano');
 assert.equal(p.title,'Roof Repair Plano');assert.equal(p.canonical[0],'https://roofing.example.com/plano');assert.match(p.robots,/noindex/);assert.equal(p.entities[0].telephone,'123');assert.equal(p.links[0],'/other');
});
const requests=[];
const fakeFetch=async(url,options)=>{
 requests.push(url);assert.equal(options.redirect,'manual');
 const p=new URL(url).pathname;
 if(p==='/robots.txt')return new Response('User-agent: *\nDisallow: /secret',{headers:{'content-type':'text/plain'}});
 if(p==='/sitemap.xml')return new Response('<urlset><url><loc>https://roofing.example.com/plano</loc></url></urlset>',{headers:{'content-type':'application/xml'}});
 if(p==='/')return new Response('<title>Home</title><link rel="canonical" href="/"><a href="/plano">Plano</a><a href="/secret">blocked</a><a href="https://other.example.com">external</a><a href="/redirect">redirect</a>',{headers:{'content-type':'text/html'}});
 if(p==='/plano')return new Response('<title>Roof Repair Plano</title><h1>Roof Repair Plano</h1><link rel="canonical" href="/plano"><script type="application/ld+json">{"@type":"LocalBusiness","name":"Roof Co","telephone":"123"}</script>',{headers:{'content-type':'text/html'}});
 if(p==='/redirect')return new Response('',{status:302,headers:{location:'https://other.example.com/private'}});
 return new Response('Not found',{status:404});
};
test('live crawl pipeline respects boundaries, robots and redirect policy',async()=>{
 const {pages}=await crawl(c,()=>{},fakeFetch,'atlas.example.com',async()=>{});
 assert.ok(!requests.some(x=>x.includes('other.example.com')||x.endsWith('/secret')));
 assert.equal(pages.find(p=>p.url.endsWith('/secret')).blocked,true);
 const report=analyze(pages,c);
 assert.equal(report.summary.covered,1);
 assert.equal(report.summary.not_observed,1);
 assert.ok(report.findings.some(x=>x.code==='ENTITY_PHONE_MISMATCH'));
});
test('robots error fails closed',async()=>{await assert.rejects(crawl(c,()=>{},async()=>new Response('',{status:403}),'',async()=>{}),/robots.txt/);});
test('HTTP API validates origin, and disables audits without quota DB',async()=>{
 const headers={'content-type':'application/json','origin':'https://atlas.example.com'};
 const bad=await worker.fetch(new Request('https://atlas.example.com/api/audit',{method:'POST',headers:{...headers,origin:'https://other.example.com'},body:JSON.stringify(valid)}),{});
 assert.equal(bad.status,403);
 const unavailable=await worker.fetch(new Request('https://atlas.example.com/api/audit',{method:'POST',headers,body:JSON.stringify(valid)}),{});
 assert.equal(unavailable.status,503);
});
test('public UI and status route',async()=>{
 const res=await worker.fetch(new Request('https://atlas.example.com/'),{});
 const html=await res.text();assert.match(html,/Run live website audit/);assert.match(html,/HTML report/);assert.match(res.headers.get('content-security-policy'),/frame-ancestors/);
 const health=await worker.fetch(new Request('https://atlas.example.com/health'),{});assert.equal((await health.json()).status,'ok');
});
test('end-to-end API streams a real report from controlled HTTP fixtures',async()=>{
 const original=globalThis.fetch;
 const originalRandom=Math.random;
 globalThis.fetch=fakeFetch;Math.random=()=>.9;
 const quotaCalls=[];
 const db={prepare(sql){return {bind(...args){quotaCalls.push(args);return {first:async()=>({count:1}),run:async()=>({})}}}}};
 try{
 const res=await worker.fetch(new Request('https://atlas.example.com/api/audit',{method:'POST',headers:{'content-type':'application/json',origin:'https://atlas.example.com','CF-Connecting-IP':'203.0.113.5'},body:JSON.stringify(valid)}),{DB:db});
 assert.equal(res.status,200);
 const events=(await res.text()).trim().split('\n').map(JSON.parse);
 assert.equal(events.at(-1).type,'result');
 assert.equal(events.at(-1).report.summary.covered,1);
 assert.equal(quotaCalls.length,3);
 }finally{globalThis.fetch=original;Math.random=originalRandom}
});
