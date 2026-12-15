'use strict';
/* Two presentations, one analysis core. No trading actions. */
(()=>{
const mobile=document.documentElement.dataset.edition==='mobile';
const base=render;
const icon42=i=>`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[i]}"/></svg>`;
const go42=(p,tab)=>{if(tab)extraTab=tab; if(page===p){render();window.scrollTo(0,0)}else document.querySelector(`#nav [data-lggo="${p}"]`)?.click()};
function mobileHome42(){
 const account=bridge?.account,c=account?.currency||'USD',fmt=n=>Number.isFinite(n)?new Intl.NumberFormat('fr-FR',{minimumFractionDigits:2,maximumFractionDigits:2}).format(n)+' '+esc(c):'—';
 const equity=demo?balance:account?.equity,capital=demo?balance:account?.balance,profit=!demo&&Array.isArray(bridge?.positions)?bridge.positions.reduce((s,p)=>s+Number(p.profit||0),0):null;
 const b=current4(),last=b?.at(-1)?.c,prev=b?.at(-21)?.c,pct=Number.isFinite(last)&&prev?100*(last/prev-1):null,q=Neural4.get(b).at(-1);
 return `<div class="m42home"><section class="m42card m42account"><div class="m42heading"><span class="m42glyph"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/></svg></span><h2>Compte de trading</h2><small>${demo?'Simulation':bridge?'Instantané':'Déconnecté'}</small></div><div class="m42numbers"><div><small>Équité</small><strong>${fmt(equity)}</strong></div><div><small>P&amp;L ouvert</small><strong class="${profit>0?'mint':profit<0?'rose':''}">${fmt(profit)}</strong></div></div><details><summary>Solde et informations</summary><p>Capital : ${fmt(capital)} · ${demo?'Données fictives':esc(account?.server||'Aucun compte')}</p><p>P&amp;L journalier : non disponible.</p></details></section><button class="m42card m42quote" data-m42go="5"><div class="m42heading"><span class="m42glyph gold">${assetIcon33(asset)}</span><div><b>${esc(asset)}</b><small>${demo?'Simulation':'Dernier instantané disponible'}</small></div><div class="m42price"><strong>${Number.isFinite(last)?format4(last,precisionDigits()):'—'}</strong><small class="${pct>=0?'mint':'rose'}">${pct===null?'—':(pct>=0?'+':'')+pct.toFixed(2)+' % / 20 bar.'}</small></div></div>${b?spark4(b.slice(-40).map(x=>x.c),pct>=0?'#62e3bc':'#f18aa5'):'<p>Aucune cotation disponible.</p>'}</button><button class="m42card m42brain" data-m42go="2"><div class="m42heading"><img src="art-brain.svg" alt=""><div><h2>Brain Vision</h2><small>${esc(asset)} · ${frame4(tf)}</small></div><span class="m42arrow">›</span></div><strong class="${q?.ready?signClass4(q.score):''}">${q?.ready?Neural4.orientation(q.score):'Analyse indisponible'}</strong><small>${q?.ready?(q.score>0?'+':'')+q.score+' pts · score descriptif, non probabiliste':'Historique requis'}</small></button><div class="m42shortcuts"><button data-m42go="6" data-m42tab="Research">${icon42(5)}<b>Backtest</b></button><button data-m42go="6" data-m42tab="Radar">${icon42(2)}<b>Radar</b></button><button data-m42go="3">${icon42(3)}<b>Guardian</b></button></div><details class="m42card m42details"><summary>Performance et détails du compte</summary><div id="m42oldhome"></div></details></div>`;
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
   if(page===0){let old=document.querySelector('.lghome');if(old){old.insertAdjacentHTML('beforebegin',mobileHome42());$('m42oldhome').append(old);}}
   if(page===6){const grid=document.querySelector('.lgmodules');if(grid){grid.insertAdjacentHTML('afterbegin',`<button data-m42go="4"><span>${icon42(4)}</span><b>Système</b><small>Connexion et préférences</small></button><button data-m42go="3"><span>${icon42(3)}</span><b>Guardian</b><small>Gestion du risque</small></button>`);}}
   if(page===4){const art=document.querySelector('.lgsettingsart');if(art)art.hidden=true;const settings=document.querySelector('.lgsettings');if(settings){const c=bridge?.account;settings.insertAdjacentHTML('beforebegin',`<button id="m42systemLink" class="m42card m42account"><div class="m42heading"><span class="m42glyph">${icon42(4)}</span><div><h2>Connexion MT5</h2><small>${demo?'Simulation · aucune connexion':bridge?'Instantané reçu · lecture seule':'Hors connexion'}</small></div><span class="m42arrow">›</span></div><small>${!demo&&c?.server?esc(c.server):'Passerelle locale sur PC · MetaQuotes-Demo'}</small></button>`);$('m42systemLink').onclick=()=>document.querySelector('[data-lgsetting="Connexion MT5"]')?.click();}}
   document.querySelectorAll('[data-m42go]').forEach(x=>x.onclick=()=>go42(+x.dataset.m42go,x.dataset.m42tab));
 }
 if(page===5)chart42();
};
})();
