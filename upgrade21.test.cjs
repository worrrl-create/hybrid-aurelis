const {test}=require('node:test'),a=require('node:assert/strict'),u=require('../WEB/upgrade21');
function storage(){let m=new Map();return {get length(){return m.size},key:i=>[...m.keys()][i],getItem:k=>m.get(k)??null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}}
test('export exclut jetons et données live',()=>{let s=storage();s.setItem('aurelis-journal','[]');s.setItem('aurelis-live-v12-x','secret');s.setItem('token','secret');a.deepEqual(u.backup(s).data,{'aurelis-journal':'[]'})});
test('restauration autorisée uniquement',()=>{let s=storage();a.equal(u.restore(s,{version:21,data:{'aurelis-journal':'[]',token:'secret'}}),1);a.equal(s.getItem('token'),null)});
test('restauration invalide sans écriture',()=>{let s=storage();a.throws(()=>u.restore(s,{version:21,data:{'aurelis-journal':'[]','aurelis-research':'bad'}}));a.equal(s.length,0)});
test('CSV valide',()=>a.equal(u.csv('t,o,h,l,c,v\n1,2,3,1,2,0').length,1));
test('CSV doublon rejeté',()=>a.throws(()=>u.csv('t,o,h,l,c,v\n1,2,3,1,2,0\n1,2,3,1,2,0')));
test('CSV champ vide rejeté',()=>a.throws(()=>u.csv('t,o,h,l,c,v\n1,2,3,1,2,')));
test('Guardian marge après risque',()=>a.equal(u.risk({initial:10000,day:10000,equity:9800,daily:500,total:1000,extra:50}).remaining,250));
test('Guardian risque négatif rejeté',()=>a.throws(()=>u.risk({initial:10000,day:10000,equity:9800,daily:500,total:1000,extra:-50})));
