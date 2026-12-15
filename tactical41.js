'use strict';
/* AURELIS Tactical 4.1 — deterministic OHLC research, not a probability or execution engine. */
const Tactical41=(()=>{
 const profiles=Object.freeze({scalp:Object.freeze({pivot:2,life:18,window:6}),intraday:Object.freeze({pivot:3,life:36,window:12}),swing:Object.freeze({pivot:5,life:72,window:24})});
 const active=s=>['waiting','testing','swept'].includes(s.state);
 const sign=s=>s===1?'BUY':'SELL';
 function valid(b){return Array.isArray(b)&&b.every((q,i)=>q&&[q.o,q.h,q.l,q.c].every(Number.isFinite)&&q.l>0&&q.l<=Math.min(q.o,q.c)&&q.h>=Math.max(q.o,q.c)&&Number.isFinite(+new Date(q.t))&&(!i||+new Date(q.t)>+new Date(b[i-1].t)))}
 function analyze(b,profile='intraday'){
  const cfg=Object.hasOwn(profiles,profile)?profiles[profile]:null;if(!cfg||!valid(b))throw Error('Historique OHLC ou profil invalide');
  const k=cfg.pivot, zones=[],events=[];let high=null,low=null,bias=0;
  function log(z,i,state,reason){z.state=state;z.updated=i;z.history.push({i,t:+new Date(b[i].t),state,reason});}
  for(let i=0;i<b.length;i++){
   const q=b[i],j=i-k,prev=b[i-1];
   // A pivot is only known k closed bars after the pivot itself. Strict extrema avoid duplicate equal pivots.
   if(j>=k){const p=b[j],others=b.slice(j-k,i+1).filter((_,n)=>n!==k);if(others.every(x=>p.h>x.h))high={i:j,known:i,p:p.h,broken:false};if(others.every(x=>p.l<x.l))low={i:j,known:i,p:p.l,broken:false};}
   let event=null;
   if(high&&!high.broken&&prev&&prev.c<=high.p&&q.c>high.p){event={i,pivot:high.i,known:high.known,p:high.p,side:1,type:bias===-1?'CHoCH':bias===1?'BOS':'BREAK'};high.broken=true;bias=1;}
   else if(low&&!low.broken&&prev&&prev.c>=low.p&&q.c<low.p){event={i,pivot:low.i,known:low.known,p:low.p,side:-1,type:bias===1?'CHoCH':bias===-1?'BOS':'BREAK'};low.broken=true;bias=-1;}
   if(event)events.push(event);
   for(const z of zones){if(!active(z))continue;
    if(z.side===1?q.c<z.low:q.c>z.high){log(z,i,'invalid','Clôture au-delà de la borne d’invalidation');continue;}
    if(i-z.created>cfg.life||(z.touch!=null&&i-z.touch>cfg.window)){log(z,i,'expired','Délai de confirmation dépassé');continue;}
    if(z.state==='waiting'&&q.h>=z.low&&q.l<=z.high){z.touch=i;log(z,i,'testing','Retour dans la zone');continue;}
    // Strict sequential confirmations: no same-candle touch/sweep/break assumptions.
    if(z.state==='testing'&&prev&&(z.side===1?q.l<prev.l&&q.c>prev.l:q.h>prev.h&&q.c<prev.h)){z.sweep=i;log(z,i,'swept','Balayage de la bougie précédente, réintégration en clôture');continue;}
    if(z.state==='swept'&&event&&event.side===z.side){z.confirm=i;log(z,i,'confirmed',event.type+' de même sens confirmé en clôture');}
   }
   if(i>=2){const a=b[i-2];let side=0,lo=0,hi=0;if(q.l>a.h){side=1;lo=a.h;hi=q.l}else if(q.h<a.l){side=-1;lo=q.h;hi=a.l}if(side){const z={id:sign(side)+'-'+(+new Date(q.t)),side,low:lo,high:hi,created:i,createdAt:+new Date(q.t),touch:null,sweep:null,confirm:null,history:[]};log(z,i,'waiting','FVG de trois bougies clôturées');zones.push(z);}}
  }
  const p=b.at(-1)?.c;const distance=z=>p<z.low?z.low-p:p>z.high?p-z.high:0;
  // Prefer progressed confirmations, then nearest zone. No inferred success probability.
  const rank={swept:0,testing:1,waiting:2};const candidates=zones.filter(active).sort((a,b)=>rank[a.state]-rank[b.state]||distance(a)-distance(b)||b.created-a.created);
  const buy=candidates.filter(z=>z.side===1),sell=candidates.filter(z=>z.side===-1);
  return {profile,events,zones,bias,priority:candidates[0]||null,alternative:candidates.find(z=>z.side!==candidates[0]?.side)||candidates[1]||null,buy:buy.slice(0,2),sell:sell.slice(0,2),archive:zones.filter(z=>!active(z)).sort((a,b)=>b.updated-a.updated),ready:b.length>=2*k+3};
 }
 const memo=new WeakMap();function get(b,end=b?.length,profile='intraday'){if(!b)return analyze([],profile);let m=memo.get(b);if(!m){m=new Map();memo.set(b,m)}let key=profile+':'+end;if(!m.has(key)){if(m.size>=8)m.delete(m.keys().next().value);m.set(key,analyze(b.slice(0,end),profile))}return m.get(key)}
 return {analyze,get,profiles,active};
})();
if(typeof module==='object')module.exports=Tactical41;
