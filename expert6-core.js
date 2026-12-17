'use strict';
/* Deterministic OHLC research. No orders, no prediction or calibrated probability. */
const Expert6=(()=>{
 const validBars=b=>Array.isArray(b)&&b.every((x,i)=>x&&[x.o,x.h,x.l,x.c,x.v,+new Date(x.t)].every(Number.isFinite)&&x.l>0&&x.l<=Math.min(x.o,x.c)&&x.h>=Math.max(x.o,x.c)&&x.v>=0&&(!i||+new Date(x.t)>+new Date(b[i-1].t)));
 function bars(raw){if(!Array.isArray(raw))throw Error('Historique invalide');let b=raw.map(x=>({...x,t:new Date(x.t*1000)}));if(!validBars(b))throw Error('Historique OHLC invalide');return b}
 function freshness(z,elapsed=0,threshold=30000){if(!z||!Number.isFinite(z.tick_ms)||!Number.isFinite(z.server_ms)||z.tick_ms<=0)return {state:'unknown',age:null};let age=z.server_ms-z.tick_ms+Math.max(0,elapsed);return {state:age< -5000?'clock':age>threshold?'stale':'fresh',age:Math.max(0,age)}}
 function sweeps(b,period=20){let result=[];for(let i=period;i<b.length;i++){const prev=b.slice(i-period,i),q=b[i],hi=Math.max(...prev.map(x=>x.h)),lo=Math.min(...prev.map(x=>x.l));if(q.h>hi&&q.c<hi)result.push({i,t:q.t,p:hi,side:'BSL',extreme:q.h});if(q.l<lo&&q.c>lo)result.push({i,t:q.t,p:lo,side:'SSL',extreme:q.l})}return result}
 function orderBlocks(b,events){let blocks=[];for(let e of events){for(let j=e.i-1;j>=Math.max(0,e.i-12);j--){let q=b[j];if((e.side>0&&q.c<q.o)||(e.side<0&&q.c>q.o)){
     const z={side:e.side,i:j,created:e.i,low:q.l,high:q.h,state:'active'};
     for(let k=e.i+1;k<b.length;k++){let x=b[k];if(e.side>0?x.c<z.low:x.c>z.high){z.state='invalid';z.invalid=k;break}if(x.h>=z.low&&x.l<=z.high)z.state='tested'}
     blocks.push(z);break;
   }}}return blocks}
 function context(b,events=[]){if(!validBars(b)||!b.length)return null;let q=b.at(-1),start=+new Date(q.t),day=Math.floor(start/86400000),p=0,v=0;for(let x of b){if(Math.floor(+new Date(x.t)/86400000)===day){p+=(x.h+x.l+x.c)/3*x.v;v+=x.v}}
  return {sweeps:sweeps(b),blocks:orderBlocks(b,events),lastEvent:events.at(-1)||null,vwap:v?p/v:null,partialDay:Math.floor(+new Date(b[0].t)/86400000)===day}
 }
 function levels(zone,b,atr){
  if(!zone||!b.length||!Number.isFinite(atr)||atr<=0)return null;
  let entry=(zone.low+zone.high)/2,invalid=zone.side>0?zone.low:zone.high,risk=Math.abs(entry-invalid);if(risk<=0)return null;
  let prices=b.slice(-60).map(x=>zone.side>0?x.h:x.l).filter(x=>zone.side*(x-entry)>0);
  let target=prices.length?(zone.side>0?Math.max(...prices):Math.min(...prices)):null;
  return {entry,invalid,target,r:target==null?null:Math.abs(target-entry)/risk};
 }
 // A missing reference is distinct from an empty workspace. Changes to different keys merge.
 function merge(base,local,remote){const data={},conflicts=[];for(let k of new Set([...Object.keys(base||{}),...Object.keys(local),...Object.keys(remote)])){
   const a=base?.[k],l=local[k],r=remote[k];let val;
   if(l===r)val=l;
   else if(base==null){if(l===undefined)val=r;else if(r===undefined)val=l;else{conflicts.push(k);continue}}
   else if(l===a)val=r;else if(r===a)val=l;else{conflicts.push(k);continue}
   if(val!==undefined)data[k]=val;
  }return {data,conflicts}}
 return {validBars,bars,freshness,sweeps,orderBlocks,context,levels,merge};
})();
if(typeof module==='object')module.exports=Expert6;
