/* Browser-independent runtime smoke: executes every UI script in HTML order.
   DOM stub checks logic and generated markup, NOT real layout or pointer behavior. */
const {test}=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const web=path.join(__dirname,'../WEB'),html=fs.readFileSync(path.join(web,'index.html'),'utf8');
function storage(){let m=new Map();return {get length(){return m.size},getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,String(v)),removeItem:k=>m.delete(k),key:i=>[...m.keys()][i]??null}}
function start(mobile=false){
 let loc={origin:'http://127.0.0.1:8765',hostname:'127.0.0.1',protocol:'http:',port:'8765',search:''},nodes=new Map(),event=()=>{},element=()=>({dataset:{},style:{},classList:{add(){},remove(){},toggle(){},contains(){return false}},addEventListener:event,append(){},querySelector(){return null},querySelectorAll(){return []},setAttribute(){},innerHTML:'',textContent:'',hidden:false});
 const doc={documentElement:{dataset:{edition:'pc'}},body:element(),getElementById:k=>nodes.get(k)||null,querySelector:()=>null,querySelectorAll:()=>[],createElement:element,addEventListener:event,hidden:false};
 const c=vm.createContext({console,URL,URLSearchParams,Date,Math,Intl,JSON,Number,Array,Object,Set,Map,WeakMap,Promise,Error,RegExp,performance,AbortController,document:doc,location:loc,navigator:{userAgent:mobile?'iPhone':'Desktop',platform:'',maxTouchPoints:mobile?5:0},localStorage:storage(),sessionStorage:storage(),setInterval:()=>0,setTimeout:()=>0,clearTimeout(){},clearInterval(){},addEventListener:event,matchMedia:()=>({matches:false}),alert(){},confirm(){return true},innerWidth:mobile?390:1536});
 c.window=c;
 for(let m of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g)){const source=m[1]?fs.readFileSync(path.join(web,m[1].split('?')[0]),'utf8'):m[2];if(source.trim()==='render();')continue;vm.runInContext(source,c,{filename:m[1]||'index.html'})}
 return {c,doc,nodes,run:s=>vm.runInContext(s,c)};
}
const data=Array.from({length:80},(_,i)=>({t:1700000000+i*900,o:3800+i*.1,h:3801+i*.1,l:3799+i*.1,c:3800+i*.1,v:100}));
const account={login:123,balance:10000,equity:9999,margin_free:9800,currency:'USD',server:'MetaQuotes-Demo'};
test('all scripts load in original order on PC and iPhone; live connection and forming bar are separate',async()=>{
 for(let mob of [false,true]){
 let {run,doc,c}=start(mob);assert.equal(doc.documentElement.dataset.edition,mob?'mobile':'pc');
 c.history=data;c.account=account;c.fetch=async u=>({ok:true,json:async()=>u.includes('/catalog')?{catalog:[{name:'XAUUSD.x',digits:2,visible:true},{name:'EURUSD.a',digits:5,visible:true}]}:u.includes('/account')?{account,positions:[],risk:{known_to_stop:0,unknown_positions:0}}:u.includes('/snapshot')?{symbol:'XAUUSD.x',requested:'XAUUSD.x',tf:15,bars:data,account,positions:[]}:u.includes('/quote')?{symbol:'XAUUSD.x',tf:15,bid:3810,ask:3810.2,tick_ms:Date.now(),server_ms:Date.now(),closed_t:data.at(-1).t,bar:{t:data.at(-1).t+900,o:3808,h:3811,l:3807,c:3810,v:100}}:{}});
 run("render=()=>{};page=5;asset='XAUUSD';tf=15");
 assert.equal(await run("connect6('a'.repeat(64))"),true);
 assert.equal(run("asset"),'XAUUSD.x');await run('pollQuote6()');
 assert.equal(run("displayPrice6(current4())"),3810);
 assert.equal(run("current4().at(-1).c"),data.at(-1).c);
 assert.match(run('status6()'),/^LIVE/);
 assert.match(run('brainExpertPanel6().innerHTML'),/Brain Vision Expert/);
 assert.match(run('bridgeHTML()'),/Code d’association/);
 run('liveQuote6.tick_ms-=60000');
 assert.match(run('status6()'),/tick ancien/);
 assert.equal(run('displayPrice6(current4())'),data.at(-1).c);
 assert.equal(run("digitsExpert6('EURUSD.a')"),5);
 }
});
test('workspace formats and private sync excludes token and live server data',()=>{
 let {run}=start();let result=run("localStorage.setItem('aurelis-journal','[]');localStorage.setItem('aurelis-live-session','secret');localStorage.setItem('aurelis-live-guardian',JSON.stringify({active:'live',profiles:{live:{name:'Demo'}}}));localWorkspace6()");
 assert.ok(result['aurelis-journal']); assert.ok(result['aurelis-live-guardian']);assert.equal(result['aurelis-live-session'],undefined);
});
test('private sync transfers two workspaces and requests explicit conflict resolution',async()=>{
 let pc=start(),phone=start(true),remote={version:4,revision:0,data:{},updated_ms:null};
 const clone=x=>JSON.parse(JSON.stringify(x));
 for(let d of [pc,phone]){
  d.c.location.reload=()=>{};
  d.c.fetch=async (u,opts)=>{
   if(opts.method==='POST'){let x=JSON.parse(opts.body);if(x.revision!==remote.revision)return {ok:false,status:409,json:async()=>({detail:'Conflict'})};remote={version:4,revision:remote.revision+1,data:clone(x.data)}}
   return {ok:true,json:async()=>clone(remote)}
  };
  d.run("render=()=>{};demo=false;session4={origin:location.origin,token:'a'.repeat(64)};liveAccount6={account:{login:123},received:performance.now()}");
 }
 pc.run("localStorage.setItem('aurelis-journal',JSON.stringify([{title:'PC',note:'Note'}]))");
 await pc.run('syncRun6(true)');assert.equal(remote.revision,1);
 await phone.run('syncRun6(true)');assert.equal(phone.run("localStorage.getItem('aurelis-journal')"),null);assert.equal(phone.run('!!syncPending6'),true);
 await phone.run("syncRun6(true,'apply')");assert.equal(phone.run("JSON.parse(localStorage.getItem('aurelis-journal'))[0].title"),'PC');
 pc.run("localStorage.setItem('aurelis-journal',JSON.stringify([{title:'PC modifié',note:'Note'}]))");await pc.run('syncRun6(true)');
 phone.run("localStorage.setItem('aurelis-journal',JSON.stringify([{title:'iPhone modifié',note:'Note'}]))");await phone.run('syncRun6(true)');
 assert.equal(phone.run("syncPending6.conflicts[0]"),'aurelis-journal');
 assert.equal(phone.run("JSON.parse(localStorage.getItem('aurelis-journal'))[0].title"),'iPhone modifié');
 await phone.run("syncRun6(true,'remote')");assert.equal(phone.run("JSON.parse(localStorage.getItem('aurelis-journal'))[0].title"),'PC modifié');
});
