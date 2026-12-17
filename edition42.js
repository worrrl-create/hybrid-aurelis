'use strict';
/* Two presentations, one analysis core. No trading actions. */
(()=>{
const mobile=document.documentElement.dataset.edition==='mobile';
const base=render;
const icon42=i=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[i]}"/></svg>`;
const go42=(p,tab)=>{if(tab)extraTab=tab; if(page===p){render();window.scrollTo(0,0)}else document.querySelector(`#nav [data-lggo="${p}"]`)?.click()};
/* Watchlist: native iOS typography, aligned values and consistent data provenance. */
const watchNames6={XAUUSD:'Or / Dollar US',EURUSD:'Euro / Dollar US',GBPUSD:'Livre / Dollar US',NAS100:'Nasdaq 100',BTCUSD:'Bitcoin / Dollar US',USDJPY:'Dollar US / Yen',AUDUSD:'Dollar australien / US',NZDUSD:'Dollar NZ / US',USDCAD:'Dollar US / Canada',USDCHF:'Dollar US / Franc suisse'};
function watchSpark6(cl,i){
 if(cl.length<2)return '<span class="aw6empty" aria-hidden="true">—</span>';
 const base=cl[0],last=cl.at(-1),color=last>base?'var(--aw-up)':last<base?'var(--aw-down)':'var(--aw-neutral)',lo=Math.min(...cl),hi=Math.max(...cl),range=hi-lo||Math.max(Math.abs(base)*.0001,1e-8),x=j=>2+92*j/(cl.length-1),y=v=>4+34*(hi-v)/range+(hi===lo?17:0),d=cl.map((v,j)=>`${j?'L':'M'}${x(j).toFixed(2)} ${y(v).toFixed(2)}`).join(' '),gid='aw6grad'+i;
 return `<svg class="aw6spark" viewBox="0 0 96 48" aria-hidden="true"><defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${color}" stop-opacity=".32"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs><path d="${d} L94 47 L2 47Z" fill="url(#${gid})"/><path d="M2 ${y(base)} H94" stroke="${color}" stroke-width=".8" stroke-dasharray="3 2" opacity=".8"/><path d="${d}" fill="none" stroke="${color}" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/></svg>`;
}
function watchlist6(){
 const symbols=demo?[...new Set(['XAUUSD','EURUSD','GBPUSD','NAS100','BTCUSD','USDJPY',...assets,asset])].filter(s=>s!=='XAUUSD.x'||asset===s):[...new Set([asset,...assets])].slice(0,20);
 const fmtPct=n=>new Intl.NumberFormat('fr-FR',{minimumFractionDigits:2,maximumFractionDigits:2,signDisplay:'exceptZero'}).format(n)+' %';
 const rows=symbols.map((s,i)=>{const prevAsset=asset;let b,digits;try{asset=s;b=current4();digits=precisionDigits()}finally{asset=prevAsset}const live=(!demo&&typeof watchQuoteExpert6==='function')?watchQuoteExpert6(s):null;const cl=live?.closes?.length?live.closes.slice(): (b||[]).slice(-21).map(v=>v.c).filter(Number.isFinite);const last=live?.price??cl.at(-1);if(live?.price!=null&&cl.length)cl[cl.length-1]=live.price;const pct=cl.length===21&&cl[0]>0?100*(last/cl[0]-1):null,dir=pct===null?'missing':pct>0?'up':pct<0?'down':'neutral';const title=(live?.state?live.state+' · ':'')+(watchNames6[s]||watchNames6[s.split('.')[0]]||'Instrument');return `<button type="button" class="aw6row" data-aw6asset="${esc(s)}" aria-label="Ouvrir ${esc(s)} dans Marchés"><span class="aw6name"><strong>${esc(s)}</strong><small>${esc(title)}</small></span><span class="aw6mini">${watchSpark6(cl,i)}</span><span class="aw6quote"><strong>${Number.isFinite(last)?format4(last,live?.digits??digits):'—'}</strong><span class="aw6pct ${dir}">${pct===null?'—':fmtPct(pct)}</span></span></button>`}).join('');
 return `<section class="aw6list" aria-label="Actifs suivis"><div class="aw6heading"><h2>Actifs suivis</h2><small>${demo?'Simulation · données fictives':'MT5 · cotations échantillonnées'}<br>Variation sur 20 bougies · ${frame4(tf)}</small></div><div class="aw6rows">${rows}</div><small class="aw6foot">Touchez un actif pour ouvrir son graphique.</small></section>`;
}
function mobileHome42(){
 const account=bridge?.account,c=account?.currency||'USD',fmt=n=>Number.isFinite(n)?new Intl.NumberFormat('fr-FR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(n)+' '+esc(c):'—';
 const equity=demo?balance:account?.equity,capital=demo?balance:account?.balance,profit=!demo&&Array.isArray(bridge?.positions)?bridge.positions.reduce((s,p)=>s+Number(p.profit||0),0):null;
 const b=current4(),last=b?.at(-1)?.c,prev=b?.at(-21)?.c,pct=Number.isFinite(last)&&prev?100*(last/prev-1):null,q=Neural4.get(b).at(-1);
 return `<div class="m42home"><section class="m42card m42account"><div class="m42heading"><span class="m42glyph"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/></svg></span><h2>Compte de trading</h2><small>${demo?'Simulation':bridge?'Instantané':'Déconnecté'}</small></div><div class="m42numbers"><div><small>Équité</small><strong>${fmt(equity)}</strong></div><div><small>P&amp;L ouvert</small><strong class="${profit>0?'mint':profit<0?'rose':''}">${fmt(profit)}</strong></div></div><details><summary>Solde et informations</summary><p>Capital : ${fmt(capital)} · ${demo?'Données fictives':esc(account?.server||'Aucun compte')}</p><p>P&amp;L journalier : non disponible.</p></details></section>${watchlist6()}<button class="m42card m42brain" data-m42go="2"><div class="m42heading"><img src="art-brain.svg" alt=""><div><h2>Brain Vision</h2><small>${esc(asset)} · ${frame4(tf)}</small></div><span class="m42arrow">›</span></div><strong class="${q?.ready?signClass4(q.score):''}">${q?.ready?Neural4.orientation(q.score):'Analyse indisponible'}</strong><small>${q?.ready?(q.score>0?'+':'')+q.score+' pts · score descriptif, non probabiliste':'Historique requis'}</small></button><div class="m42shortcuts"><button data-m42go="6" data-m42tab="Research">${icon42(5)}<b>Backtest</b></button><button data-m42go="6" data-m42tab="Radar">${icon42(2)}<b>Radar</b></button><button data-m42go="3">${icon42(3)}<b>Guardian</b></button></div><details class="m42card m42details"><summary>Performance et détails du compte</summary><div id="m42oldhome"></div></details></div>`;
}
function chart42(){let panel=$('marketpanel');if(!panel)return;let rail=panel.querySelector('.mrail');if(!rail)return;
 if(mobile){
  // One palette only. Keep the existing drawing and analysis handlers intact.
  const actions=panel.querySelector('.action33');const more=document.createElement('button');more.id='more42';more.type='button';more.textContent='•••';more.setAttribute('aria-label','Autres commandes du graphique');more.setAttribute('aria-expanded','false');actions.append(more);
  const tray=document.createElement('div');tray.id='tray42';tray.hidden=true;tray.setAttribute('aria-label','Commandes avancées');actions.after(tray);
  for(const id of ['moptions','mstyle31','mreplay','mstep','replayPlay4','replaySpeed4','mundo','mredo','mdeleteQuick']){const el=$(id);if(el){if(id==='mresetQuick'){el.hidden=false;el.textContent='Recentrer'}tray.append(el)}}
  const close=document.createElement('button');close.textContent='Fermer';close.onclick=()=>more.click();tray.append(close);
  more.onclick=()=>{tray.hidden=!tray.hidden;more.setAttribute('aria-expanded',String(!tray.hidden))};
  if(replay){for(const id of ['mstep','replayPlay4','replaySpeed4']){const el=$(id);if(el)actions.insertBefore(el,more)}}
  let reset=document.createElement('button');reset.id='fit42';reset.textContent='Recentrer';reset.title='Réinitialiser les axes';reset.onclick=()=>$('mreset')?.click();actions.insertBefore(reset,more);
  // Add-asset remains available via the advanced commands, not a second toolbar.
  const add=$('addasset');if(add){add.textContent='+ Actif';tray.append(add)}
  const snapBtn=$('msnap');if(snapBtn)tray.append(snapBtn);
  const full=$('mfull');if(full){full.setAttribute('aria-label',expanded?'Quitter le plein écran':'Plein écran');full.querySelector('span').textContent=expanded?'Quitter':'Plein écran'}
 }
}
render=function(){base();document.body.dataset.edition42=mobile?'mobile':'pc';const nav=$('nav');if(!nav)return;
 if(mobile){
   const settings=nav.querySelector('[data-lggo="4"]'),guardian=nav.querySelector('[data-lggo="3"]');if(settings)settings.hidden=true;if(guardian)guardian.hidden=true;
   if(page===3||page===4)nav.querySelector('[data-lggo="6"]')?.setAttribute('aria-current','true');
   const head=document.querySelector('.lgpagehead');if(page===0&&head){head.querySelector('h1').textContent='Tableau de bord';head.querySelector('p').textContent='Bienvenue sur Hybrid Aurelis';}
   if(page===0){let old=document.querySelector('.lghome');if(old){old.insertAdjacentHTML('beforebegin',mobileHome42());old.querySelectorAll('.lgnews,.lgwatchcard').forEach(el=>el.remove());$('m42oldhome').append(old);}}
   if(page===6){const grid=document.querySelector('.lgmodules');if(grid){grid.insertAdjacentHTML('afterbegin',`<button data-m42go="4"><span>${icon42(4)}</span><b>Système</b><small>Connexion et préférences</small></button><button data-m42go="3"><span>${icon42(3)}</span><b>Guardian</b><small>Gestion du risque</small></button>`);}}
   if(page===4){const art=document.querySelector('.lgsettingsart');if(art)art.hidden=true;const settings=document.querySelector('.lgsettings');if(settings){const c=bridge?.account;settings.insertAdjacentHTML('beforebegin',`<button id="m42systemLink" class="m42card m42account"><div class="m42heading"><span class="m42glyph">${icon42(4)}</span><div><h2>Connexion MT5</h2><small>${demo?'Simulation · aucune connexion':bridge?'Instantané reçu · lecture seule':'Hors connexion'}</small></div><span class="m42arrow">›</span></div><small>${!demo&&c?.server?esc(c.server):'Passerelle locale sur PC · MetaQuotes-Demo'}</small></button>`);$('m42systemLink').onclick=()=>document.querySelector('[data-lgsetting="Connexion MT5"]')?.click();}}
   document.querySelectorAll('[data-m42go]').forEach(x=>x.onclick=()=>go42(+x.dataset.m42go,x.dataset.m42tab));
   document.querySelectorAll('[data-aw6asset]').forEach(x=>x.onclick=()=>{asset=x.dataset.aw6asset;if(!assets.includes(asset))assets.push(asset);loadMarks();storePrefs();go42(5)});
 }
 if(!mobile && page===0){
   const old=document.querySelector('.lgwatchcard');
   if(old){old.outerHTML=watchlist6();document.querySelector('.aw6list')?.classList.add('lgwatchcard','lgcard');}
   document.querySelector('.lgnews')?.remove();
   document.querySelectorAll('[data-aw6asset]').forEach(x=>x.onclick=()=>{asset=x.dataset.aw6asset;if(!assets.includes(asset))assets.push(asset);loadMarks();storePrefs();go42(5);document.querySelector('[data-lglayout="1"]')?.click();});
 }
 if(page===5)chart42();
};
})();
