const {test}=require('node:test'),a=require('node:assert/strict'),q=require('../WEB/quant-core');
test('EMA constante',()=>a.equal(q.ema([4,4,4,4],3),4));
test('EMA historique insuffisant',()=>a.equal(q.ema([1],3),null));
test('RSI neutre',()=>a.equal(q.rsi(Array(20).fill(5)),50));
test('RSI hausse',()=>a.equal(q.rsi(Array.from({length:20},(_,i)=>i+1)),100));
test('Volume arrondi au pas inférieur',()=>{let p=q.position({budget:40,entry:2700,stop:2696,target:2712,side:'long',contract:100,step:.01,min:.01,max:10,fees:7});a.equal(p.lots,.09);a.ok(p.loss<=40);});
test('Stop invalide',()=>a.throws(()=>q.position({budget:40,entry:10,stop:11,target:12,side:'long',contract:100,step:.01,min:.01,max:10})));
test('Drawdown et séries',()=>{let s=q.stats([2,-1,-3,4]);a.equal(s.drawdown,4);a.equal(s.maxStreak,2);a.equal(s.net,2);});
test('Replay sans futur',()=>{let b=[1,2,3].map(t=>({t,o:2,h:3,l:1,c:2,v:0}));a.equal(q.replay(b,1).length,2);a.throws(()=>q.validate([b[0],b[0]]));});
