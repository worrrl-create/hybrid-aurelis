'use strict';
/* Descriptive, causal indicators: no future bars, no calibrated probability. */
const Neural4=(()=>{
 const avg=a=>a.reduce((s,v)=>s+v,0)/a.length;
 const ema=(a,n)=>{let v=a[0];return a.map(x=>v+=(x-v)*2/(n+1))};
 const sign=(v,eps=0)=>v>eps?1:v< -eps?-1:0;
 function series(b){if(!Array.isArray(b)||!b.length)return [];const c=b.map(q=>q.c),e20=ema(c,20),e50=ema(c,50),e12=ema(c,12),e26=ema(c,26),mac=e12.map((x,i)=>x-e26[i]),signal=ema(mac,9);let gain=0,loss=0,atr=0;
 return b.map((q,i)=>{let p=b[i-1],d=p?q.c-p.c:0,tr=p?Math.max(q.h-q.l,Math.abs(q.h-p.c),Math.abs(q.l-p.c)):q.h-q.l;atr=i<14?(atr*i+tr)/(i+1):(atr*13+tr)/14;if(i>0){if(i<=14){gain+=Math.max(d,0)/14;loss+=Math.max(-d,0)/14}else{gain=(gain*13+Math.max(d,0))/14;loss=(loss*13+Math.max(-d,0))/14}}let rsi=i>=14?(gain+loss?100*gain/(gain+loss):50):null;
 let prev=b.slice(Math.max(0,i-20),i),w=b.slice(Math.max(0,i-19),i+1),hi=prev.length?Math.max(...prev.map(x=>x.h)):null,lo=prev.length?Math.min(...prev.map(x=>x.l)):null,vol=prev.length?avg(prev.map(x=>x.v)):0,mean=avg(w.map(x=>x.c)),sd=Math.sqrt(avg(w.map(x=>(x.c-mean)**2))),width=mean?400*sd/mean:null,ready=i>=59;
 let trend=sign(e20[i]-e50[i],atr*.08),momentum=sign((rsi??50)-50,5),structure=hi!==null&&q.c>hi?1:lo!==null&&q.c<lo?-1:0;let votes=[trend,momentum,structure],up=votes.filter(x=>x>0).length,down=votes.filter(x=>x<0).length,neutral=3-up-down;
 return {ready,t:q.t,ema20:e20[i],ema50:e50[i],rsi,atr:i>=13?atr:null,macd:mac[i],signal:signal[i],hist:mac[i]-signal[i],hi,lo,trend,momentum,structure,up,down,neutral,score:ready?Math.round((up-down)*100/3):null,vol:vol?q.v/vol:null,width,ret:i>=20?100*(q.c/c[i-20]-1):null,oracle:rsi>=70?'Surachat':rsi!==null&&rsi<=30?'Survente':trend&&momentum&&trend!==momentum?'Tendance et momentum opposés':null,fvg:i>=2?(q.l>b[i-2].h?{low:b[i-2].h,high:q.l,side:1}:q.h<b[i-2].l?{low:q.h,high:b[i-2].l,side:-1}:null):null};});}
 const cache=new WeakMap();function get(b){if(!b)return [];if(!cache.has(b))cache.set(b,series(b));return cache.get(b)}
 const orientation=s=>s==null?'Indisponible':s>=67?'Haussière marquée':s>0?'Haussière':s<=-67?'Baissière marquée':s<0?'Baissière':'Neutre / partagée';
 return {series,get,orientation};
})();
if(typeof module==='object')module.exports=Neural4;
/* Coordinates anchored to actual timestamps, not the current snapshot start. */
const Anchor4=(()=>{
 function toTime(i,b,tf){let t=b.map(z=>+new Date(z.t));if(i<0)return t[0]+i*tf*60000;if(i>=t.length-1)return t.at(-1)+(i-t.length+1)*tf*60000;let k=Math.floor(i);return t[k]+(i-k)*(t[k+1]-t[k])}
 function toIndex(t,b,tf){let a=b.map(z=>+new Date(z.t));if(t<=a[0])return (t-a[0])/(tf*60000);if(t>=a.at(-1))return a.length-1+(t-a.at(-1))/(tf*60000);let lo=0,hi=a.length-1;while(hi-lo>1){let m=(lo+hi)>>1;if(a[m]<=t)lo=m;else hi=m}return lo+(t-a[lo])/(a[hi]-a[lo])}
 function transform(marks,fn){return marks.map(m=>{let v={...m};for(let k of ['a','b','c','d','e'])if(m[k])v[k]=fn(m[k]);if(Array.isArray(m.points))v.points=m.points.map(fn);return v})}
 function encode(m,b,tf){return transform(m,p=>({t:toTime(p.i,b,tf),p:p.p}))}
 function decode(m,b,tf){return transform(m,p=>({i:toIndex(p.t,b,tf),p:p.p}))}
 return {encode,decode};})();
if(typeof module==='object')module.exports.Anchor4=Anchor4;
/* Closed-bar resampling: only complete UTC-aligned buckets, never fill gaps. */
const Frames4=(()=>{
 function aggregate(b,from,to){if(![from,to].every(Number.isInteger)||from<=0||to<from||to%from!==0)return [];if(from===to)return b.slice();let step=from*60000,span=to*60000,n=to/from,groups=new Map();for(let x of b){let t=+new Date(x.t),k=Math.floor(t/span)*span;if(!groups.has(k))groups.set(k,[]);groups.get(k).push(x)}let out=[];for(let [k,g] of groups){if(g.length!==n||g.some((q,i)=>+new Date(q.t)!==k+i*step))continue;out.push({t:new Date(k),o:g[0].o,h:Math.max(...g.map(x=>x.h)),l:Math.min(...g.map(x=>x.l)),c:g.at(-1).c,v:g.reduce((a,x)=>a+x.v,0)})}return out}
 return {aggregate};})();
/* Research model: fixed EMA rule, long/cash, next-open executions, proportional costs. */
const Research4=(()=>{
 function backtest(b,{fast=20,slow=50,feeBps=5,capital=10000}={}){if(!Array.isArray(b)||!Number.isInteger(fast)||!Number.isInteger(slow)||fast<2||slow<=fast||b.length<slow+2||!Number.isFinite(feeBps)||feeBps<0||feeBps>=10000||!Number.isFinite(capital)||capital<=0)throw Error('Paramètres ou historique insuffisants');let fee=feeBps/10000,a=b[0].c,z=a,cash=capital,units=0,entry=0,curve=[capital],trades=[],peak=capital,dd=0;let want=false;for(let i=1;i<b.length;i++){let q=b[i];if(![q.o,q.c].every(x=>Number.isFinite(x)&&x>0))throw Error('Prix invalide');if(i>=slow){if(want&&units===0){entry=cash;units=cash/(q.o*(1+fee));cash=0}else if(!want&&units){cash=units*q.o*(1-fee);trades.push(cash-entry);units=0}}a+=(q.c-a)*2/(fast+1);z+=(q.c-z)*2/(slow+1);want=a>z;let val=cash+units*q.c*(1-fee);curve.push(val);peak=Math.max(peak,val);dd=Math.max(dd,(peak-val)/peak)}let end=curve.at(-1),open=!!units;if(open)trades.push(end-entry);let baseline=capital*b.at(-1).c/(b[slow].o*(1+fee))*(1-fee);return {capital,end,ret:(end/capital-1)*100,baseline:(baseline/capital-1)*100,drawdown:dd*100,trades:trades.length,win:trades.length?trades.filter(x=>x>0).length/trades.length:null,curve,open};}
 return {backtest};})();
if(typeof module==='object'){module.exports.Frames4=Frames4;module.exports.Research4=Research4}
