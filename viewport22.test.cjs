const {test}=require('node:test'),a=require('node:assert/strict'),fs=require('node:fs');
const src=fs.readFileSync(require('node:path').join(__dirname,'../WEB/market.js'),'utf8');
const fn=src.match(/function boundOffset\(v\)\{[^}]+\}/)[0];
const bound=new Function('count','replayEnd','v',fn+';return boundOffset(v)');
test('projection bornée et historique',()=>{a.equal(bound(65,360,-100),-52);a.equal(bound(65,360,1000),295);a.equal(bound(65,360,-12),-12)});
test('projection ne révèle aucune bougie replay future',()=>{let data=Array.from({length:360},(_,i)=>i),replayEnd=180,offset=-12,count=65,viewEnd=replayEnd-offset,start=viewEnd-count,end=Math.min(replayEnd,viewEnd);a.equal(data.slice(start,end).at(-1),179);a.equal(viewEnd-end,12)});
