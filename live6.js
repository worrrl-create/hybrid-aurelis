'use strict';
/* Live Expert — shared PC / iPhone frontend; read-only MT5. */
let liveQuote6=null, liveCatalog6=[], liveWatch6=new Map(), liveAccount6=null,liveFrames6=null;
let stream6='Déconnecté',sessionError6='',liveActive6=true,lastRtt6=null;
let historyBusy6=false, lastHistory6=0, lastAccount6=0, lastWatch6=0,lastMtf6=0;
let inputAt6=0,held6=false,quoteBusy6=false,watchBusy6=false,accountBusy6=false,mtfBusy6=false;
const validOrigin6=()=>location.origin==='http://127.0.0.1:8765'||(location.protocol==='https:'&&location.hostname.endsWith('.ts.net'));
const activity6=()=>{inputAt6=Date.now()};
document.addEventListener('pointerdown',()=>{activity6();held6=true},true);
for(const n of ['pointerup','pointercancel','blur'])window.addEventListener(n,()=>held6=false,true);
document.addEventListener('keydown',activity6,true);
const idle6=()=>!held6&&!pending&&!patternPoints.length&&Date.now()-inputAt6>1400&&!document.querySelector('dialog[open]')&&!['INPUT','SELECT','TEXTAREA'].includes(document.activeElement?.tagName)&&!['indpanel','style31','layersPanel4'].some(id=>$(id)&&!$(id).hidden);
const storedSession6=()=>{try{return sessionStorage.getItem('aurelis-live-session')}catch{return null}};
function storeSession6(token){try{token?sessionStorage.setItem('aurelis-live-session',token):sessionStorage.removeItem('aurelis-live-session')}catch{}}
function digitsExpert6(s){return !demo?liveCatalog6.find(q=>q.name===s)?.digits??liveWatch6.get(s)?.digits:null}
function ageText6(ms){return ms==null?'âge inconnu':ms<1000?'moins de 1 s':Math.floor(ms/1000)+' s'}
function watchQuoteExpert6(s){let q=liveWatch6.get(s);if(!q||q.tf!==tf)return null;if(q.error)return {state:'Indisponible',closes:[],error:q.error};let phase=Expert6.freshness(q,performance.now()-q.received),transport=performance.now()-q.received;return {...q,price:q.bid>0?q.bid:q.last>0?q.last:null,state:transport>7000?'Flux interrompu':phase.state==='fresh'?'Tick récent':phase.state==='clock'?'Horloge à vérifier':'Dernier tick ancien'}}
function chartQuote6(b=current4()){
 const z=liveQuote6;
 return !demo&&!replay&&z&&z.symbol===asset&&z.tf===tf&&z.session===session4&&z.request===request4&&z.bar&&b?.length&&z.closed_t*1000===+b.at(-1).t&&+z.bar.t>+b.at(-1).t?z:null;
}
function freshLive6(b=current4()){
 const z=chartQuote6(b),elapsed=z?performance.now()-z.received:Infinity;
 return z&&elapsed<5000&&Expert6.freshness(z,elapsed).state==='fresh'?z:null;
}
function displayPrice6(b){return chartQuote6(b)?.bar.c??b?.at(-1)?.c;}
function patchNumbers6(el,next){
 if(!el||!next||el.isEqualNode(next))return;
 if(el.nodeType===3){el.data=next.data;return}
 for(const a of next.attributes)if(el.getAttribute(a.name)!==a.value)el.setAttribute(a.name,a.value);
 if(el.childNodes.length!==next.childNodes.length||Array.from(el.childNodes).some((n,i)=>n.nodeName!==next.childNodes[i].nodeName)){el.replaceChildren(...next.childNodes);return}
 Array.from(el.childNodes).forEach((n,i)=>patchNumbers6(n,next.childNodes[i]));
}
function updateAccountFields6(){
 const a=bridge?.account;if(!a)return;
 const money=n=>new Intl.NumberFormat('fr-FR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(n);
 const profit=bridge.positions.reduce((s,p)=>s+Number(p.profit||0),0),currency=' '+(a.currency||'USD');
 const put=(el,v)=>{if(el&&el.textContent!==v)el.textContent=v};
 if(page===0){
 document.querySelectorAll('.lgheroStats strong').forEach((e,i)=>put(e,money([a.balance,a.equity,profit][i])+currency));
 document.querySelectorAll('.m42numbers strong').forEach((e,i)=>{put(e,money(i?profit:a.equity)+currency);if(i)e.className=profit>0?'mint':profit<0?'rose':''});
 put(document.querySelector('.m42account details p'),'Capital : '+money(a.balance)+currency+' · '+(a.server||'Aucun compte'));
 }else if(page===1)positions623();
}
function sweep6(b,end=b?.length||0){return Expert6.sweeps((b||[]).slice(0,end))}
function paintSweep6(ctx,b,{L,R,T,B,x,y,start,end},through){
 ctx.save();ctx.beginPath();ctx.rect(L,T,R-L,B-T);ctx.clip();ctx.font='600 10px sans-serif';
 for(const z of sweep6(b,through).filter(z=>z.i>=start&&z.i<end).slice(-12)){
  const c=z.side==='SSL'?'#65f6cf':'#ff9aaa',xx=x(z.i),yy=y(z.p);ctx.strokeStyle=c;ctx.fillStyle=c;ctx.setLineDash([4,3]);ctx.beginPath();ctx.moveTo(Math.max(L,x(z.i-20)),yy);ctx.lineTo(xx,yy);ctx.stroke();ctx.setLineDash([]);ctx.beginPath();ctx.arc(xx,y(z.extreme),4,0,Math.PI*2);ctx.stroke();ctx.fillText(z.side+' sweep',Math.max(L,Math.min(xx-24,R-64)),Math.max(T+12,Math.min(B-4,yy+(z.side==='SSL'?13:-5))));
 }ctx.restore()
}
const blocksCache6=new WeakMap();
function blocksFor6(b,end){let v=blocksCache6.get(b);if(!v||v.end!==end||v.profile!==profile41){v={end,profile:profile41,blocks:Expert6.orderBlocks(b.slice(0,end),Tactical41.get(b,end,profile41).events)};blocksCache6.set(b,v)}return v.blocks}
function paintBlocksExpert6(ctx,b,{L,R,T,B,x,y},end){
 ctx.save();ctx.beginPath();ctx.rect(L,T,R-L,B-T);ctx.clip();ctx.font='600 10px sans-serif';
 for(const z of blocksFor6(b,end).filter(z=>z.state!=='invalid').slice(-4)){let left=Math.max(L,x(z.created)),right=Math.min(R,x(end+7)),top=y(z.high),bottom=y(z.low);if(right<left)continue;ctx.fillStyle=z.side>0?'#62d9ce19':'#a98cff19';ctx.strokeStyle=z.side>0?'#62d9ce':'#a98cff';ctx.fillRect(left,top,right-left,bottom-top);ctx.setLineDash([2,4]);ctx.strokeRect(left,top,right-left,bottom-top);ctx.setLineDash([]);ctx.fillStyle=ctx.strokeStyle;ctx.fillText('OB '+(z.side>0?'↑':'↓'),left+3,top+12)}
 ctx.restore()
}
function paintLive6(ctx,b,g){let z=chartQuote6(b);if(!z)return;let {L,R,T,B,x,y,dx}=g,xx=x(b.length),d=z.bar;if(xx<L||xx>R)return;let c=d.c>=d.o?'#65f6cf':'#ff9aaa';ctx.save();ctx.beginPath();ctx.rect(L,T,R-L,B-T);ctx.clip();ctx.strokeStyle=c;ctx.fillStyle=c;ctx.beginPath();ctx.moveTo(xx,y(d.h));ctx.lineTo(xx,y(d.l));ctx.stroke();let w=Math.max(2,Math.min(15,dx*.7));if(chartType==='candles')ctx.fillRect(xx-w/2,Math.min(y(d.o),y(d.c)),w,Math.max(1,Math.abs(y(d.c)-y(d.o))));else{ctx.beginPath();ctx.moveTo(x(b.length-1),y(b.at(-1).c));ctx.lineTo(xx,y(d.c));ctx.stroke()}ctx.font='600 10px sans-serif';ctx.fillText(freshLive6(b)?'LIVE':'MT5',xx-w/2,Math.max(T+12,y(d.h)-6));ctx.restore()}
async function api6(path,options={},s=session4){
 if(!s)throw Error('Connexion MT5 requise');
 const start=performance.now(),ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),options.timeout||10000);
 try{
  let r=await fetch(s.origin+path,{method:options.method||'GET',headers:{Authorization:'Bearer '+s.token,...(options.body?{'Content-Type':'application/json'}:{})},body:options.body?JSON.stringify(options.body):undefined,cache:'no-store',signal:ctrl.signal});
  let x=await r.json().catch(()=>({}));if(!r.ok){let e=Error('HTTP '+r.status+(x.detail?' · '+String(x.detail):''));e.status=r.status;throw e}
  if(s!==session4)throw Error('Session remplacée');
  x._rtt_ms=Math.round(performance.now()-start);return x;
 }finally{clearTimeout(timer)}
}
function fail6(e,s){
 if(s!==session4)return;
 if(page===1&&$('mtTrades623')&&!$('mtTrades623').querySelector('button')){delete $('mtTrades623').dataset.last;$('mtTrades623').textContent='Données indisponibles · '+e.message;}sessionError6=e.message;stream6='Flux indisponible · '+e.message;
 if(e.status===401||e.status===403){liveQuote6=null;liveBars=null;liveTF=null;bridge=null;liveAccount6=null;liveWatch6.clear();liveFrames6=null;liveCatalog6=[];if(e.status===401){session4=null;request4++;storeSession6(null)};if(idle6())render()}
}
function accountValid6(x){return x?.account&&Number.isFinite(x.account.balance)&&Number.isFinite(x.account.equity)&&Array.isArray(x.positions)}
function setAccount6(x){
 if(!accountValid6(x))throw Error('Compte incomplet');
 liveAccount6={...x,received:performance.now()};sessionError6='';
 if(bridge)Object.assign(bridge,{account:x.account,positions:x.positions,risk:x.risk,account_ms:x.account_ms});
 else bridge={account:x.account,positions:x.positions,risk:x.risk,account_ms:x.account_ms};
}
function catalogMatch6(name){
 let exact=liveCatalog6.find(x=>x.name===name);if(exact)return exact.name;
 let base=name.split(/[._#]/)[0].toUpperCase(),c=liveCatalog6.filter(x=>x.name.toUpperCase()===base||['.','_','#','-'].some(k=>x.name.toUpperCase().startsWith(base+k)));
 return c.length===1?c[0].name:null
}
async function connect6(token){
 if(!validOrigin6())throw Error('Ouvrez AURELIS depuis le serveur PC ou son adresse privée HTTPS Tailscale.');
 if(!/^[a-f0-9]{64}$/i.test(token))throw Error('Collez le jeton de session AURELIS de 64 caractères généré par le PC.');
 const s={origin:location.origin,token};session4=s;request4++;liveQuote6=null;liveBars=null;bridge=null;liveAccount6=null;liveWatch6.clear();liveFrames6=null;sessionError6='';demo=false;replay=false;
 try{
  let [c,a]=await Promise.all([api6('/catalog',{},s),api6('/account',{},s)]);
  if(!Array.isArray(c.catalog))throw Error('Catalogue invalide');liveCatalog6=c.catalog.filter(x=>typeof x.name==='string'&&/^[\w.#-]{1,32}$/.test(x.name));
  setAccount6(a);storeSession6(token);stream6='Compte démo connecté · lecture seule';bridgeMessage=stream6;
  let previous=assets.map(catalogMatch6).filter(Boolean);
  assets=[...new Set([...previous,...(liveCatalog6.filter(x=>x.visible).slice(0,8).map(x=>x.name))])].slice(0,20);
  let desired=catalogMatch6(asset);if(desired){asset=desired;if(!assets.includes(asset))assets.unshift(asset)}
  else if(assets.length){asset=assets[0];bridgeMessage='Actif initial absent · '+asset+' sélectionné dans le catalogue'}
  try{localStorage.setItem('aurelis-assets',JSON.stringify(assets))}catch{}
  render();await refresh4();if(page===0)pollWatch6();return true;
 }catch(e){if(s===session4){session4=null;storeSession6(null);bridge=null;liveAccount6=null;sessionError6=e.message;bridgeMessage=e.message;render()}throw e}
}
bridgeHTML=function(){return '<section><h2>Live Expert · connexion privée</h2><p>Compte MetaQuotes-Demo · lecture seule. Sur iPhone, ouvrez la même application depuis l’adresse HTTPS privée de votre PC ou VPS.</p><label>Serveur<input id="bridgeurl" readonly value="'+esc(validOrigin6()?location.origin:'Aperçu hors connexion')+'"></label><label>Jeton de session<input id="bridgetoken" type="password" autocomplete="off" placeholder="64 caractères · généré par le PC"></label><button id="bridgeconnect">Connecter MT5</button><button id="bridgedisconnect">Déconnecter</button><div class="expertActions6"><button id="pairNew6">Associer un iPhone</button></div><p id="pairOutput6" role="status"></p><label>Code d’association (8 chiffres)<input id="pairInput6" type="text" inputmode="numeric" maxlength="8" autocomplete="one-time-code" placeholder="Code temporaire du PC"></label><button id="pairAccept6">Associer cet appareil</button><p id="bridgestatus" role="status">'+esc(bridgeMessage)+'</p></section>'};
bridgeBind=function(){
 if(!$('bridgeconnect'))return;
 const field=$('bridgetoken');
 field.addEventListener('input',()=>{const v=field.value.trim();$('bridgestatus').textContent=/^[a-f0-9]{64}$/i.test(v)?'Format correct · Cliquez sur Connecter MT5':v.length+' / 64 caractères · Vérifiez le presse-papiers';});
 $('bridgeconnect').onclick=async()=>{let token=$('bridgetoken').value.trim();$('bridgeconnect').disabled=true;try{await connect6(token)}catch(e){if($('bridgestatus'))$('bridgestatus').textContent=e.message}finally{if($('bridgeconnect'))$('bridgeconnect').disabled=false}};
 $('pairNew6').disabled=!session4;
 $('pairNew6').onclick=async()=>{try{let x=await api6('/pair-code',{method:'POST'});if($('pairOutput6')){$('pairOutput6').textContent='Code : '+x.code+' · valable 2 minutes, une seule fois.';setTimeout(()=>{if($('pairOutput6')?.textContent.includes(x.code))$('pairOutput6').textContent='Code expiré.'},120000)}}catch(e){if($('pairOutput6'))$('pairOutput6').textContent=e.message}};
 $('pairAccept6').onclick=async()=>{if(!validOrigin6()){ $('pairOutput6').textContent='Ouvrez l’adresse HTTPS privée de votre PC.';return}let code=$('pairInput6').value.trim();if(!/^\d{8}$/.test(code)){ $('pairOutput6').textContent='Saisir 8 chiffres.';return}try{let r=await fetch(location.origin+'/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code}),cache:'no-store'}),x=await r.json();if(!r.ok)throw Error(x.detail||'Association refusée');await connect6(x.token)}catch(e){if($('pairOutput6'))$('pairOutput6').textContent=e.message}};
 $('bridgedisconnect').onclick=()=>{session4=null;request4++;storeSession6(null);bridge=null;liveBars=null;liveTF=null;liveQuote6=null;liveAccount6=null;liveFrames6=null;liveWatch6.clear();liveCatalog6=[];demo=false;bridgeMessage=stream6='Déconnecté · aucune donnée fictive';render()};
};
refresh4=async function({guard}={}){
 if(!session4||demo)return false;if(historyBusy6){return false}
 const s=session4,seq=++request4,a=asset,t=tf;historyBusy6=true;lastHistory6=Date.now();
 let same=current4();
 if($('refreshStatus4'))$('refreshStatus4').textContent='Chargement…';
 try{
  const x=await api6('/snapshot?tf='+t+'&symbol='+encodeURIComponent(a),{},s),b=Expert6.bars(x.bars);
  if(!b.length||typeof x.symbol!=='string'||(x.symbol!==a&&x.requested!==a)||!accountValid6(x))throw Error('Instantané incomplet');
  if(seq!==request4||asset!==a||tf!==t||demo||replay||(guard&&!guard()))return false;
  liveBars=b;liveTF=t;asset=x.symbol;bridge=x;setAccount6(x);liveQuote6=null;liveFrames6=null;stream6='Historique reçu · en attente du tick';sessionError6='';
  if(!assets.includes(asset))assets.unshift(asset);marketLiveKey=false;storePrefs();bridgeMessage='Historique MT5 · '+new Date().toLocaleTimeString();render();return true;
 }catch(e){if(seq===request4&&asset===a&&tf===t){fail6(e,s);bridgeMessage=e.message;if($('refreshStatus4'))$('refreshStatus4').textContent=e.message;if($('bridgestatus'))$('bridgestatus').textContent=e.message;display6()}return false}
 finally{historyBusy6=false}
};
function status6(){
 if(demo)return 'Simulation · cours fictifs';
 if(replay)return 'Replay · flux suspendu';
 if(!session4)return 'MT5 déconnecté';
 if(!liveActive6)return 'Flux désactivé · dernière clôture';
 const z=liveQuote6;
 if(!z||z.symbol!==asset||z.tf!==tf||z.session!==session4||z.request!==request4)return stream6;
 const transport=performance.now()-z.received,f=Expert6.freshness(z,transport),fresh=freshLive6();
 if(transport>=5000)return 'Flux interrompu · dernier cours reçu';
 return (fresh?'LIVE · ':'MT5 · '+(f.state==='stale'?'tick ancien / marché possiblement fermé':f.state==='clock'?'horloge du serveur à vérifier':'synchronisation historique')+' · ')+
  'Bid '+priceFmt(z.bid)+' / Ask '+priceFmt(z.ask)+' · tick '+(f.state==='clock'?'horodatage décalé':ageText6(f.age))+' · réseau '+(lastRtt6??'—')+' ms'+(fresh?' · bougie en formation':chartQuote6()?' · dernier cours reçu':' · graphique : dernière clôture')
}
function display6(paint=true){
 const e=$('liveStatus6');if(e){const text=status6();if(e.textContent!==text)e.textContent=text;e.dataset.state=text.startsWith('LIVE')?'live':demo?'demo':'waiting'}
 if(page===5){let q=$('marketpanel')?.querySelector('.quote33');if(q&&paint){
 const t=document.createElement('template');t.innerHTML=marketQuote33();
 for(const sel of ['.quoteValue33','.quoteSpark33'])patchNumbers6(q.querySelector(sel),t.content.querySelector(sel));
 }
 const stamp=$('refreshStatus4'),z=chartQuote6();
 if(stamp&&!historyBusy6){const msg=z?'Dernière cotation reçue · '+new Date(z.arrival).toLocaleTimeString():status6();if(stamp.textContent!==msg)stamp.textContent=msg}
 if(paint)$('market')?.aurelisLivePaint?.()}
 const accountStatus=$('expertAccountStatus6');if(accountStatus)accountStatus.textContent=demo?'Simulation':!liveAccount6?'Compte MT5 indisponible':performance.now()-liveAccount6.received>10000?'Dernier instantané · données anciennes':'MT5 · compte reçu il y a '+ageText6(performance.now()-liveAccount6.received);
}
async function pollQuote6(){
 if(quoteBusy6||historyBusy6||!session4||demo||replay||!liveActive6||document.hidden||page!==5||!current4())return;
 quoteBusy6=true;const s=session4,a=asset,t=tf,seq=request4;
 try{const z=await api6('/quote?tf='+t+'&symbol='+encodeURIComponent(a),{timeout:6000},s);
  if(s!==session4||a!==asset||t!==tf||seq!==request4||demo||replay||page!==5)return;
  if(z.symbol!==a||z.tf!==t||!Number.isFinite(z.tick_ms)||!Number.isFinite(z.server_ms)||!Number.isFinite(z.closed_t))throw Error('Tick invalide');
  lastRtt6=z._rtt_ms;z.bar=Expert6.bars([z.bar])[0];z.received=performance.now();z.session=s;z.request=seq;
  const prev=chartQuote6();
  if(z.use_bid===true&&Number.isFinite(z.bid)&&z.bid>0&&z.tick_ms>=+z.bar.t&&z.tick_ms<+z.bar.t+t*60000){
    z.bar.c=z.bid;z.bar.h=Math.max(z.bar.h,z.bid);z.bar.l=Math.min(z.bar.l,z.bid);
  }
  z.arrival=prev&&prev.tick_ms===z.tick_ms&&prev.bar.c===z.bar.c?prev.arrival:Date.now();
  liveQuote6=z;sessionError6='';
  const b=current4();if(b&&z.closed_t*1000>+b.at(-1).t&&!held6&&!pending&&Date.now()-lastHistory6>1200){await refresh4({guard:()=>!held6&&!pending&&page===5&&s===session4});return}
  display6(!prev||prev.tick_ms!==z.tick_ms||prev.bar.c!==z.bar.c||prev.bar.h!==z.bar.h||prev.bar.l!==z.bar.l||(prev&&Expert6.freshness(prev,performance.now()-prev.received).state!==Expert6.freshness(z,0).state));
 }catch(e){if(s===session4&&a===asset&&t===tf){liveQuote6=null;fail6(e,s);display6()}}finally{quoteBusy6=false}
}
function sparkExpert6(vals){
 if(vals.length<2)return '<span class="aw6empty">—</span>';
 let lo=Math.min(...vals),hi=Math.max(...vals),col=vals.at(-1)>=vals[0]?'#31d158':'#ff453a',pts=vals.map((n,i)=>[i*100/(vals.length-1),30-(n-lo)/(hi-lo||1)*26].join(',')).join(' ');
 return '<svg class="aw6spark" viewBox="0 0 100 34" aria-hidden="true"><polyline points="'+pts+'" fill="none" stroke="'+col+'" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
}
function updateWatch6(){
 if(page!==0||demo)return;
 for(let el of document.querySelectorAll('[data-aw6asset]')){
  let q=watchQuoteExpert6(el.dataset.aw6asset);if(!q)continue;
  const name=el.querySelector('.aw6name small'),value=el.querySelector('.aw6quote strong'),pct=el.querySelector('.aw6pct'),mini=el.querySelector('.aw6mini');if(!value||!pct||!mini)continue;
  if(name){let n=q.error?'Indisponible · '+q.error:q.state+' · Bid/Last';if(name.textContent!==n)name.textContent=n}
  if(q.error){value.textContent='—';pct.textContent='—';pct.className='aw6pct';mini.innerHTML='—';continue}
  let cl=q.closes.filter(Number.isFinite).slice();if(q.price!=null&&cl.length)cl[cl.length-1]=q.price;
  value.textContent=format4(q.price,q.digits);let p=cl.length>=21&&cl[0]>0?100*(cl.at(-1)/cl[0]-1):null;
  pct.textContent=p==null?'—':(p>0?'+':'')+format4(p)+' %';pct.className='aw6pct '+(p>0?'up':p<0?'down':'');let svg=sparkExpert6(cl);if(mini.dataset.spark!==svg){mini.innerHTML=svg;mini.dataset.spark=svg}
 }
}
async function pollWatch6(){
 if(watchBusy6||!session4||demo||replay||document.hidden||page!==0)return;watchBusy6=true;lastWatch6=Date.now();let s=session4,t=tf;
 try{let names=[...new Set([asset,...assets])].slice(0,20),x=await api6('/watch?tf='+t+'&symbols='+encodeURIComponent(names.join(',')),{},s);if(t!==tf||page!==0||demo)return;
  if(!Array.isArray(x.quotes))throw Error('Cotations invalides');
  liveWatch6=new Map(x.quotes.map(q=>[q.requested,{...q,tf:t,server_ms:x.server_ms,received:performance.now()}]));updateWatch6();
 }catch(e){fail6(e,s);if(page===0){for(let q of liveWatch6.values())q.received=-1000000;updateWatch6()}}finally{watchBusy6=false}
}
async function pollAccount6(){
 if(accountBusy6||!session4||demo||replay||document.hidden||![0,1,3,5].includes(page))return;accountBusy6=true;lastAccount6=Date.now();let s=session4,p=page;
 try{let x=await api6('/account',{},s);if(demo)return;setAccount6(x);if(page===3)updateGuardianExpert6();if(page===p&&[0,1].includes(p))updateAccountFields6();if(page===5)$('market')?.aurelisLivePaint?.();display6(false)}catch(e){fail6(e,s);updateGuardianExpert6();display6(false)}finally{accountBusy6=false}
}
async function pollFrames6(){
 if(mtfBusy6||!session4||demo||replay||document.hidden||![2,5].includes(page)||!current4())return;mtfBusy6=true;lastMtf6=Date.now();let s=session4,a=asset;
 try{let x=await api6('/analysis?symbol='+encodeURIComponent(a),{},s);if(a!==asset||demo||replay)return;
 liveFrames6={symbol:a,result:Object.fromEntries(Object.entries(x.frames||{}).map(([k,v])=>[k,v.bars?Neural4.series(Expert6.bars(v.bars)).at(-1):null])),received:performance.now()};updateBrainFrames6();
 }catch(e){fail6(e,s);liveFrames6=null;updateBrainFrames6()}finally{mtfBusy6=false}
}
function catalogDialog6(){
 const d=document.createElement('dialog');d.className='liveDialog6';d.innerHTML='<h2>Catalogue MT5</h2><p>Instruments exacts du compte démo. Jusqu’à 20 actifs suivis.</p><input id="catSearch6" placeholder="Rechercher XAU, EUR, BTC…" aria-label="Rechercher un actif"><div class="catalogList6" id="catList6"></div><button id="catRefresh6">Actualiser le catalogue</button><button id="catClose6">Fermer</button>';document.body.append(d);
 d.addEventListener('close',()=>d.remove());$('catClose6').onclick=()=>d.close();
 let paint=()=>{let q=$('catSearch6').value.toLowerCase(),rows=liveCatalog6.filter(x=>(x.name+' '+x.description).toLowerCase().includes(q)).slice(0,80);$('catList6').innerHTML=rows.map(x=>'<div class="catalogRow6"><button data-catsym="'+esc(x.name)+'"><b>'+esc(x.name)+'</b><small>'+esc(x.description)+'</small></button><button aria-label="Suivre '+esc(x.name)+'" data-catfollow="'+esc(x.name)+'">'+(assets.includes(x.name)?'−':'+')+'</button></div>').join('')||'<p>Aucun instrument correspondant.</p>';
 d.querySelectorAll('[data-catsym]').forEach(x=>x.onclick=()=>{asset=x.dataset.catsym;if(!assets.includes(asset)){if(assets.length>=20)assets.pop();assets.unshift(asset)}saveAssets6();selected=-1;pending=null;patternPoints=[];offset=-12;replay=false;storePrefs();d.close();page=5;render();refresh4()});
 d.querySelectorAll('[data-catfollow]').forEach(x=>x.onclick=()=>{let v=x.dataset.catfollow;if(v===asset)return;if(assets.includes(v))assets=assets.filter(a=>a!==v);else{if(assets.length>=20){alert('20 actifs maximum. Retirez d’abord un actif.');return}assets.push(v)}saveAssets6();paint()})};
 $('catSearch6').oninput=paint;$('catRefresh6').onclick=async()=>{try{let x=await api6('/catalog');liveCatalog6=x.catalog.filter(q=>typeof q.name==='string'&&/^[\w.#-]{1,32}$/.test(q.name));paint()}catch(e){if($('catList6'))$('catList6').textContent=e.message}};paint();d.showModal();
}
function saveAssets6(){try{localStorage.setItem('aurelis-assets',JSON.stringify(assets))}catch{}}
function updateBrainFrames6(){
 let el=$('brainFrames6');if(!el)return;
 let b=current4();let results=liveFrames6?.symbol===asset&&!replay&&performance.now()-liveFrames6.received<60000?liveFrames6.result:null;
 el.innerHTML=[15,60,240].map(t=>{let q=results?.[t]??(tf===t?Neural4.get(replay?b?.slice(0,replayEnd):b).at(-1):null);return '<div><small>'+frame4(t)+'</small><b class="'+(q?.ready?signClass4(q.score):'muted')+'">'+esc(q?.ready?Neural4.orientation(q.score):'Indisponible')+'</b></div>'}).join('');
}
function brainExpertPanel6(){
 let b=current4();if(!b?.length)return null;if(replay)b=b.slice(0,replayEnd);
 let r=result41(b,b.length),q=Neural4.get(b).at(-1),x=Expert6.context(b,r.events);if(!x)return null;
 let z=x.sweeps.at(-1),ob=x.blocks.filter(v=>v.state!=='invalid').at(-1),e=x.lastEvent,levels=Expert6.levels(r.priority,b,q?.atr);
 const levelText=levels?'<div class="livegrid6">'+[['Entrée théorique (milieu de zone)',levels.entry],['Invalidation (borne de zone)',levels.invalid],['Cible historique indicative',levels.target]].map(([k,v])=>'<div><small>'+k+'</small><b>'+format4(v,precisionDigits())+'</b></div>').join('')+'</div><small>Ratio géométrique : '+format4(levels.r)+' R · sans coûts ni probabilité ; aucune recommandation d’exécution.</small>':'<p>Aucun scénario actif avec niveaux calculables.</p>';
 let el=document.createElement('section');el.id='visionLive6';el.className='v6card violet6';
 el.innerHTML='<div class="t41line"><div><h2>Brain Vision Expert</h2><small>'+esc(asset)+' · '+frame4(tf)+' · '+esc(source4())+'</small></div><button id="tacticalLive6">'+(indicators.has('Brain Tactical')?'Désactiver Tactical':'Activer Tactical')+'</button></div>'+
 '<div class="livegrid6">'+[['Orientation',q?.ready?Neural4.orientation(q.score)+' · '+q.score+' pts':'Historique insuffisant'],['Structure',e?e.type+' · '+direction4(e.side)+' · '+format4(e.p,precisionDigits()):'Aucune cassure confirmée'],['Momentum',q?.ready?direction4(q.momentum)+' · RSI '+format4(q.rsi):'—'],['Volatilité','ATR '+format4(q?.atr,precisionDigits())],['Liquidité',z?z.side+' · '+format4(z.p,precisionDigits()):'Aucun sweep'],['Order Block estimé',ob?(ob.side>0?'Haussier':'Baissier')+' · '+format4(ob.low,precisionDigits())+' – '+format4(ob.high,precisionDigits()):'Aucun actif'],['VWAP tick (UTC)',format4(x.vwap,precisionDigits())+(x.partialDay?' · historique partiel':'')],['Oracle',q?.oracle||'Pas de contradiction détectée']].map(([n,v])=>'<div><small>'+esc(n)+'</small><b>'+esc(v)+'</b></div>').join('')+'</div>'+
 '<h3>Analyse multi-périodes</h3><div id="brainFrames6" class="livegrid6"></div><div class="expertActions6"><button id="sweepLive6">'+(indicators.has('Brain Liquidity')?'Masquer':'Afficher')+' les sweeps</button><button id="blocksLive6">'+(indicators.has('Brain Order Blocks')?'Masquer':'Afficher')+' les Order Blocks</button><button id="quantOverlay6">VWAP · Profil · Ichimoku</button></div>'+
 '<div class="t41scenarios"><div><small>Scénario prioritaire</small>'+scenario41(r.priority,true)+'</div><div><small>Alternative</small>'+scenario41(r.alternative,true)+'</div></div>'+levelText+
 '<details><summary>Historique des sweeps ('+x.sweeps.length+')</summary>'+x.sweeps.slice(-12).reverse().map(v=>'<div class="line"><span>'+v.side+' · '+v.t.toISOString().slice(5,16).replace('T',' ')+' UTC</span><b>'+format4(v.p,precisionDigits())+'</b></div>').join('')+'</details><p>Confirmations sur bougies clôturées. Zones et volumes de ticks estimés à partir des OHLC, non issus d’un carnet d’ordres. Aucun ordre transmis.</p>';
 return el;
}
function activateBrain6(added){
 for(let k of added)indicators.add(k);storePrefs();render();pulse623();
}
function toggleBrain6(k){if(indicators.has(k)){indicators.delete(k);storePrefs();render()}else activateBrain6([k])}
function bindBrain6(){
 if(!$('visionLive6'))return;updateBrainFrames6();$('tacticalLive6').onclick=()=>toggleBrain6('Brain Tactical');$('sweepLive6').onclick=()=>toggleBrain6('Brain Liquidity');$('blocksLive6').onclick=()=>toggleBrain6('Brain Order Blocks');$('quantOverlay6').onclick=()=>activateBrain6(['VWAP','Profil','Ichimoku']);
}
function settings6(){
 const d=document.createElement('dialog');d.className='liveDialog6';
 d.innerHTML='<h2>Réglages du graphique</h2><label>Unité de temps<select id="tfLive6">'+[1,5,15,30,60,240,1440].map(t=>'<option value="'+t+'" '+(tf===t?'selected':'')+'>'+frame4(t)+'</option>').join('')+'</select></label><label>Type<select id="typeLive6"><option value="candles">Bougies</option><option value="line">Ligne</option></select></label><label>Palette<select id="paletteLive6">'+[['crystal','Cristal'],['classic','Classique'],['contrast','Contraste']].map(([k,n])=>'<option value="'+k+'" '+(k===candlePalette5?'selected':'')+'>'+n+'</option>').join('')+'</select></label><label><input id="snapLive6" type="checkbox" '+(snap?'checked':'')+'> Aimant OHLC</label><label><input id="pollLive6" type="checkbox" '+(liveActive6?'checked':'')+'> Flux Live (cible 300 ms)</label><button id="applyLive6">Appliquer</button><button id="closeLive6">Fermer</button>';
 document.body.append(d);$('typeLive6').value=chartType;d.addEventListener('close',()=>d.remove());$('closeLive6').onclick=()=>d.close();$('applyLive6').onclick=()=>{let t=+$('tfLive6').value;chartType=$('typeLive6').value;candlePalette5=$('paletteLive6').value;snap=$('snapLive6').checked;liveActive6=$('pollLive6').checked;if(!liveActive6)liveQuote6=null;try{localStorage.setItem('aurelis-candle5',candlePalette5)}catch{}if(t!==tf){tf=t;offset=-12;pending=null;patternPoints=[];selected=-1;replay=false;loadMarks()}storePrefs();d.close();render();if(!demo&&!current4())refresh4()};d.showModal()
}
const renderBeforeLive6=render;
render=function(){
 renderBeforeLive6();
 if(page===5){
  const p=$('marketpanel');
  if(p){
   if($('moptions'))$('moptions').onclick=settings6;let style=$('mstyle31');if(style){let prev=style.onclick;style.onclick=e=>{if(!marks.length)settings6();else prev?.(e)}}
   const status=document.createElement('div');status.id='liveStatus6';status.className='liveStatus6';status.setAttribute('role','status');(p.querySelector('.quote33')||p.querySelector('.mhead'))?.after(status);display6(false);
   if(!expanded){let ep=brainExpertPanel6();if(ep){p.after(ep);bindBrain6()}}
  }
  for(const id of ['assetFull33','mtf','missingAsset4','missingTF4']){let el=$(id);if(el){let prev=el.onchange;el.onchange=e=>{prev?.(e);if(!demo&&session4&&!current4())refresh4()}}}
  p?.querySelectorAll('[data-asset]').forEach(el=>{let prev=el.onclick;el.onclick=e=>{prev?.(e);if(!demo&&session4&&!current4())refresh4()}});
  if(!demo&&liveCatalog6.length){if($('addasset'))$('addasset').onclick=catalogDialog6;else if(!p){let b=document.createElement('button');b.textContent='Catalogue MT5';b.onclick=catalogDialog6;$('view').append(b)}}
 }else if(page===2){let ep=brainExpertPanel6();if(ep){$('view').append(ep);bindBrain6()}}
 else if(page===0){
   if(!demo){const list=document.querySelector('.aw6list');if(list&&liveCatalog6.length){let b=document.createElement('button');b.className='v6chip';b.textContent='Gérer les actifs';b.onclick=catalogDialog6;list.append(b)}updateWatch6()}
 }
 if([0,1,3].includes(page)&&!demo){let status=document.createElement('div');status.id='expertAccountStatus6';status.className='liveStatus6';$('view').prepend(status);display6(false)}
 if(page===3)renderGuardianExpert6();
 if(page===1&&!demo&&session4)tradeView623();
 if(page===5&&$('brainHud4')){
  const btn=$('brainHud4'),prev=btn.onclick;
  btn.onclick=e=>{prev?.call(btn,e);if($('hudPanel4')&&!$('hudPanel4').hidden)pulse623()};
 }
 if(page===4){renderSyncExpert6();if($('demo'))$('demo').onclick=()=>{if(demo){demo=false;bridgeMessage='Connectez MT5';render();document.querySelector('[data-lgsetting="Connexion MT5"]')?.click()}else{session4=null;request4++;storeSession6(null);bridge=null;liveBars=null;liveTF=null;liveQuote6=null;liveAccount6=null;liveFrames6=null;liveWatch6.clear();liveCatalog6=[];demo=true;render()}}}
};
// Sequential scheduling and no concurrent quote requests. Actual frequency is bounded by network/MT5.
setInterval(()=>{
 if(document.hidden||demo||replay||!session4)return;
 if([2,5].includes(page)&&!current4()&&!historyBusy6&&Date.now()-lastHistory6>4000)refresh4();
 if(page===5){let e=$('liveStatus6'),was=e?.dataset.state==='live',now=!!freshLive6();display6(was!==now);pollQuote6()}
 if(page===2&&idle6()&&!historyBusy6&&Date.now()-lastHistory6>30000)refresh4({guard:()=>page===2&&idle6()});
 if(page===0&&Date.now()-lastWatch6>1800)pollWatch6();
 if([0,1,3,5].includes(page)){display6(false);if(Date.now()-lastAccount6>3000)pollAccount6();if(page===3&&liveAccount6&&performance.now()-liveAccount6.received>10000)updateGuardianExpert6()}
 if([2,5].includes(page)&&Date.now()-lastMtf6>20000)pollFrames6();
},300);
document.addEventListener('visibilitychange',()=>{if(!document.hidden){held6=false;pollQuote6();lastAccount6=lastWatch6=lastMtf6=0}});

function pulse623(){
 const chart=$('market');
 if(!chart||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 $('pulse623')?.remove();
 const layer=document.createElement('canvas'),box=chart.getBoundingClientRect();
 if(!box.width||!box.height)return;
 layer.id='pulse623';layer.setAttribute('aria-hidden','true');
 layer.style.cssText='position:fixed;pointer-events:none;z-index:9999;mix-blend-mode:screen';
 const w=box.width,h=box.height,d=Math.min(devicePixelRatio,2);
 layer.width=w*d;layer.height=h*d;layer.style.width=w+'px';layer.style.height=h+'px';
 document.body.append(layer);
 const c=layer.getContext('2d'),start=performance.now();c.scale(d,d);
 const colors=['#60fff1','#68baff','#c298ff'];
 function frame(now){
  const u=(now-start)/1550,r=chart.getBoundingClientRect();
  if(!chart.isConnected||!layer.isConnected||u>=1||w!==r.width||h!==r.height){layer.remove();return}
  layer.style.left=r.left+'px';layer.style.top=r.top+'px';
  c.clearRect(0,0,w,h);c.globalAlpha=Math.min(1,u*12,(1-u)*4);
  const x=w*(1-Math.pow(1-Math.min(1,u*1.12),2));
  const beam=c.createLinearGradient(x-w*.17,0,x+2,0);
  beam.addColorStop(0,'#44ceff00');beam.addColorStop(.97,'#44ceff23');beam.addColorStop(1,'#8affffae');
  c.fillStyle=beam;c.fillRect(x-w*.17,0,w*.17+2,h);
  for(let i=0;i<13;i++){
   const k=i/12,tx=w*(.12+.72*k),ty=h*(.41+.19*Math.sin(i*2.7)),t=Math.max(0,Math.min(1,(u-k*.31)*2.1));
   if(!t)continue;
   c.strokeStyle=c.fillStyle=c.shadowColor=colors[i%3];c.shadowBlur=6;c.lineWidth=1;
   let px,py;c.beginPath();
   for(let j=0;j<=32;j++){
    const f=j*t/32;
    px=w*.92+(tx-w*.92)*f;
    py=h*.48+(ty-h*.48)*f+h*.08*Math.sin(Math.PI*f)*Math.sin(i+f*5+u*6);
    c.lineTo(px,py);
   }
   c.save();c.globalAlpha*=.52;c.stroke();c.restore();
   c.beginPath();c.arc(px,py,2.4,0,Math.PI*2);c.fill();
   if(t===1){c.beginPath();c.arc(px,py,5,0,Math.PI*2);c.stroke()}
  }
  c.shadowBlur=0;requestAnimationFrame(frame);
 }
 requestAnimationFrame(frame);
}
function levels623(c,{L,R,T,B,y}){
 if(!session4||demo||!liveAccount6||performance.now()-liveAccount6.received>10000)return;
 c.save();c.beginPath();c.rect(L,T,R-L,B-T);c.clip();c.font='600 11px system-ui';
 const used=[];
 for(const p of liveAccount6.positions.filter(v=>v.symbol===asset)){
  for(const [label,v,color] of [[p.side==='BUY'?'Achat':'Vente',p.entry,'#8aeaff'],['SL',p.sl,'#ff859f'],['TP',p.tp,'#63f6bb']]){
   if(!(v>0))continue;
   const yy=y(v);if(yy<T||yy>B)continue;
   c.strokeStyle=color;c.setLineDash([5,5]);c.lineWidth=1;c.beginPath();c.moveTo(L,yy);c.lineTo(R,yy);c.stroke();
   if(used.some(n=>Math.abs(n-yy)<16))continue;
   used.push(yy);const text=label+' '+priceFmt(v)+' · '+p.volume+' lot';
   c.fillStyle='#06192de6';c.fillRect(L+5,yy-8,c.measureText(text).width+14,16);
   c.fillStyle=color;c.fillText(text,L+12,yy+4)
  }
 }
 c.restore()
}
function tradeView623(){
 const tab=document.querySelector('[data-lgtrade][aria-pressed="true"]')?.dataset.lgtrade;
 const nav=document.querySelector('.lgtradeTabs');if(!nav||!['Positions','Historique'].includes(tab))return;
 const el=document.createElement('section');el.id='mtTrades623';el.className='v6card';el.style.cssText='padding:16px;margin:12px 0;min-width:0';nav.after(el);
 if(tab==='Positions'){
  const old=document.querySelector('.lgtablewrap');if(old){const section=old.closest('section');(section&&!section.contains(el)?section:old).style.display='none'}
  positions623();pollAccount6();
 }else{
  el.innerHTML='<h2>Exécutions MT5 · 30 jours</h2><button class="v6chip">Actualiser</button><div aria-live="polite"></div>';
  const btn=el.querySelector('button'),out=el.querySelector('div');
  btn.onclick=async()=>{
   btn.disabled=true;out.textContent='Lecture du compte…';
   try{
    const x=await api6('/deals');
    if(!el.isConnected||demo||!session4)return;
    out.innerHTML='<small>'+x.deals.length+' sur '+x.total+' exécutions · heure locale · net par exécution</small>'+x.deals.map(p=>tradeRow623(p,x.currency,true)).join('')||'';
   }catch(e){out.textContent='Historique indisponible · '+e.message}
   finally{btn.disabled=false}
  };btn.click()
 }
}
function tradeRow623(p,cur,history=false){
 const fmt=n=>Number.isFinite(n)?n.toLocaleString('fr-FR',{maximumFractionDigits:8}):'—';
 const side=history?p.side:p.side==='BUY'?'Achat':'Vente',net=history?p.net:p.profit;
 const desc=history?p.kind+' · '+new Date(p.ts).toLocaleString('fr-FR')+' · Prix '+fmt(p.price):
 'Entrée '+fmt(p.entry)+'  ·  Cours '+fmt(p.current)+'  ·  SL '+(p.sl>0?fmt(p.sl):'—')+'  ·  TP '+(p.tp>0?fmt(p.tp):'—');
 return '<div style="border-top:1px solid #97caff30;padding:13px 0;line-height:1.6"><div style="display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap"><b>'+esc(p.symbol)+' · '+esc(side)+' · '+fmt(p.volume)+' lot</b><strong style="color:'+(net<0?'#ff9aaa':'#65f6cf')+'">'+fmt(net)+' '+esc(cur||'')+'</strong></div><small>'+esc(desc)+' · #'+esc(String(p.ticket||'—'))+'</small></div>'
}
function positions623(){
 const box=$('mtTrades623');if(!box||box.querySelector('button'))return;
 const a=liveAccount6;if(!a||demo||!session4){box.textContent='En attente du compte MT5';return}
 const html='<h2>Positions MT5 · '+a.positions.length+'</h2><small>'+esc(a.account.server)+' · compte …'+esc(String(a.account.login).slice(-4))+' · P&L flottant · lecture seule</small>'+
 (a.positions.map(p=>tradeRow623(p,a.account.currency)).join('')||'<p>Aucune position ouverte.</p>');
 if(box.dataset.last!==html){box.innerHTML=html;box.dataset.last=html}
}
