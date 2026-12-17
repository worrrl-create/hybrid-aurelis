const {test}=require('node:test'), assert=require('node:assert/strict');
const E=require('../WEB/expert6-core.js');
const b=Array.from({length:22},(_,i)=>({t:new Date(1700000000000+i*60000),o:100,h:102,l:98,c:100,v:10}));
test('tick age uses server time, not device clock',()=>{assert.equal(E.freshness({tick_ms:1000,server_ms:2000},100).state,'fresh');assert.equal(E.freshness({tick_ms:1000,server_ms:31001},1).state,'stale');assert.equal(E.freshness({tick_ms:30000,server_ms:1000}).state,'clock')});
test('sweep needs confirmed close and lookback',()=>{b[20]={...b[20],h:104,c:101};assert.equal(E.sweeps(b.slice(0,20)).length,0);assert.equal(E.sweeps(b)[0].side,'BSL')});
test('order block created at confirmed break and invalidated only by a later close',()=>{let x=b.map(q=>({...q}));x[3].c=99;x[7].c=97;x[7].l=96;let e={i:5,side:1};assert.equal(E.orderBlocks(x.slice(0,6),[e])[0].state,'active');assert.equal(E.orderBlocks(x,[e])[0].state,'invalid')});
test('reject invalid candle and duplicate timestamp',()=>{assert.throws(()=>E.bars([{t:1,o:100,c:100,h:99,l:98,v:1}]));assert.equal(E.validBars([b[0],b[0]]),false)});
test('sync merges independent changes and detects concurrent same key edits',()=>{assert.deepEqual(E.merge({x:'0',y:'0'},{x:'1',y:'0'},{x:'0',y:'2'}),{data:{x:'1',y:'2'},conflicts:[]});assert.deepEqual(E.merge({x:'0'},{x:'1'},{x:'2'}).conflicts,['x']);assert.deepEqual(E.merge(null,{x:'1'},{x:'2'}).conflicts,['x']);assert.deepEqual(E.merge({x:'0'},{},{x:'0'}).data,{})});
