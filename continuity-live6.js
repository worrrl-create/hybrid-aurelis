'use strict';
/* Guardian live monitor + private continuity, opt-in and revision checked. */
const GUARD_KEY6='aurelis-live-guardian';
function readJSON6(k,def){try{return JSON.parse(localStorage.getItem(k))??def}catch{return def}}
function writeJSON6(k,x){localStorage.setItem(k,JSON.stringify(x))}
function guardProfiles6(){let x=readJSON6(GUARD_KEY6,{active:'live',profiles:{live:{name:'Compte MT5',initial:null,day:null,daily:null,total:null,date:'',equity:null,extra:0}}});if(!x.profiles||!x.profiles.live)return {active:'live',profiles:{live:{name:'Compte MT5',extra:0}}};return x}
function renderGuardianExpert6(){
 const view=$('view');if(!view)return;let profiles=guardProfiles6(),id=Object.hasOwn(profiles.profiles,profiles.active)?profiles.active:'live',p=profiles.profiles[id],live=id==='live';
 let el=document.createElement('section');el.id='guardianExpert6';el.className='v6card gold6';
 el.innerHTML='<div class="t41line"><div><h2>Guardian Live</h2><small>Limites personnelles et suivi des positions</small></div><button id="gAddExpert6">+ Profil</button></div><label>Compte / profil<select id="gProfileExpert6">'+Object.entries(profiles.profiles).map(([k,v])=>'<option value="'+esc(k)+'" '+(k===id?'selected':'')+'>'+esc(v.name)+(k==='live'?' · MT5':' · manuel')+'</option>').join('')+'</select></label>'+
 '<div id="gLiveMetrics6" class="livegrid6"></div><div class="expertFields6">'+[['initial','Capital de référence'],['day','Référence journalière'],['daily','Limite quotidienne (montant)'],['total','Limite globale (montant)'],...(!live?[['equity','Équité manuelle'],['extra','Risque additionnel estimé']]:[])].map(([k,n])=>'<label>'+n+'<input id="gExpert_'+k+'" type="number" min="'+(k==='extra'?0:0.01)+'" step="any" placeholder="À renseigner" value="'+(Number.isFinite(p[k])?esc(String(p[k])):'')+'"></label>').join('')+'<label>Date de référence journalière<input id="gExpert_date" type="date" value="'+esc(p.date||'')+'"></label></div><div class="expertActions6"><button id="gSaveExpert6">Enregistrer les limites</button>'+(!live?'<button id="gRemoveExpert6">Supprimer le profil</button>':'')+'</div><div id="gLiveResult6" role="status"></div><details><summary>Positions ouvertes et risque jusqu’au SL</summary><div id="gLivePositions6"></div></details><p>Références et limites définies par toi, y compris le jour de référence selon les règles de ton compte. Les autres profils sont manuels ; seul le compte démo choisi est connecté. Les estimations aux stops excluent frais, gaps et slippage. Aucun ordre ni blocage de trading.</p>';
 view.prepend(el);
 $('gProfileExpert6').onchange=e=>{profiles.active=e.target.value;writeJSON6(GUARD_KEY6,profiles);render()};
 $('gAddExpert6').onclick=()=>{let name=prompt('Nom du profil manuel (ex. deuxième compte)');if(!name?.trim())return;if(Object.keys(profiles.profiles).length>=20){alert('20 profils maximum');return}let key='manual-'+Date.now();profiles.profiles[key]={name:name.trim().slice(0,60),initial:null,day:null,daily:null,total:null,date:'',equity:null,extra:0};profiles.active=key;writeJSON6(GUARD_KEY6,profiles);render()};
 if($('gRemoveExpert6'))$('gRemoveExpert6').onclick=()=>{if(confirm('Supprimer ce profil manuel ?')){delete profiles.profiles[id];profiles.active='live';writeJSON6(GUARD_KEY6,profiles);render()}};
 $('gSaveExpert6').onclick=()=>{try{for(let k of ['initial','day','daily','total',...(!live?['equity','extra']:[])]){let field=$('gExpert_'+k),v=field.value.trim()===''?null:Number(field.value);if(v!==null&&(!Number.isFinite(v)||(k==='extra'?v<0:v<=0)))throw Error('Valeur monétaire invalide');p[k]=v}p.date=$('gExpert_date').value;writeJSON6(GUARD_KEY6,profiles);updateGuardianExpert6()}catch(e){$('gLiveResult6').textContent=e.message}};
 updateGuardianExpert6()
}
function updateGuardianExpert6(){
 let root=$('guardianExpert6');if(!root)return;
 let state=guardProfiles6(),p=state.profiles[state.active]||state.profiles.live,live=state.active==='live';
 let a=live&&!demo?liveAccount6:null,valid=!!(a&&performance.now()-a.received<10000&&!sessionError6),eq=live?(valid?a.account.equity:null):p.equity,cur=live&&a?a.account.currency:'devise du profil',known=live?(valid?a.risk?.known_to_stop:null):p.extra,unknown=live?(valid?a.risk?.unknown_positions:null):0;
 let values=live?[['Équité',eq],['Solde',valid?a.account.balance:null],['Marge libre',valid?a.account.margin_free:null],['P&L ouvert',valid?a.account.profit:null],['Risque jusqu’aux SL connus',known],['Positions sans risque calculable',unknown]]:[['Équité manuelle',eq],['Risque estimé',known]];
 $('gLiveMetrics6').innerHTML=values.map(([k,v])=>'<div><small>'+esc(k)+'</small><b>'+format4(v,k.startsWith('Positions')?0:2)+'</b></div>').join('');
 let positions=$('gLivePositions6');positions.innerHTML=live&&valid?(a.positions.map(x=>'<div class="line"><span>'+esc(x.symbol)+' · '+esc(x.side||'')+' · '+format4(x.volume)+' lot(s)</span><b>'+ (x.risk_to_stop==null?'SL absent / risque inconnu':format4(x.risk_to_stop)+' '+esc(cur))+'</b></div>').join('')||'<p>Aucune position ouverte.</p>'):'<p>Positions live non disponibles pour ce profil.</p>';
 let result=$('gLiveResult6');if(!p.date||![p.initial,p.day,p.daily,p.total].every(v=>Number.isFinite(v)&&v>0)){result.innerHTML='<p>Renseigne les quatre limites et la date de référence pour calculer le drawdown.</p>';return}
 if(!Number.isFinite(eq)||!Number.isFinite(known)){result.innerHTML='<p class="rose">Risque non calculable : '+(live?'données du compte non disponibles ou anciennes.':'équité ou risque manuel manquant.')+'</p>';return}
 let x=Core6.risk({initial:p.initial,day:p.day,equity:eq,daily:p.daily,total:p.total,open:known}),warning=unknown==null||unknown>0,dayAge=Math.abs(Date.now()-Date.parse(p.date+'T12:00:00Z'))/86400000,dated=!Number.isFinite(dayAge)||dayAge>1.5;
 result.innerHTML='<div class="v6riskgrid">'+[['Utilisation quotidienne',x.dailyUsed],['Utilisation globale',x.totalUsed]].map(([k,v])=>'<div><small>'+k+'</small><b>'+format4(v*100)+' %</b><div class="v6meter"><i style="width:'+Math.max(0,Math.min(100,v*100))+'%;background:'+(v>=1?'#ff8ca7':v>=.7?'#ffce83':'#50eac1')+'"></i></div></div>').join('')+'</div><p>Marge quotidienne : <b>'+format4(x.dailyRemaining)+'</b> · marge globale : <b>'+format4(x.totalRemaining)+'</b></p><p>Après pertes connues aux SL : <b>'+format4(x.afterRisk)+' '+esc(cur)+'</b></p><p class="'+(warning||dated||x.afterRisk<=0?'rose':'mint')+'">'+(warning?'Risque incomplet : '+(unknown??'nombre inconnu')+' position(s) sans estimation. ': '')+(dated?'Référence journalière ancienne : à vérifier. ': '')+(x.afterRisk<=0?'Limite personnalisée atteinte ou menacée.':warning||dated?'Aucune conclusion de sécurité possible.':'Sous les seuils saisis, selon les données et hypothèses présentes.')+'</p>';
}
// Continuity: explicit opt-in, revision guarded. Remote changes never silently replace an open workspace.
let syncBusy6=false,syncPending6=null,syncMessage6='Synchronisation désactivée',lastSync6=0;
function syncKey6(){let id=liveAccount6?.account?.login??bridge?.account?.login;return id&&session4?'aurelis-sync-local-'+session4.origin+'-'+id:null}
function syncPrefs6(){let k=syncKey6();return k?readJSON6(k,{enabled:false,base:null}):{enabled:false,base:null}}
function syncStore6(p){let k=syncKey6();if(k)writeJSON6(k,p)}
function localWorkspace6(){return Continuity4.backup(localStorage).data}
function sameWorkspace6(a,b){if(!a||!b)return a===b;let keys=new Set([...Object.keys(a),...Object.keys(b)]);return [...keys].every(k=>a[k]===b[k])}
function syncStatus6(){let el=$('syncStatus6');if(el)el.textContent=syncMessage6;let pending=$('syncReview6');if(pending)pending.hidden=!syncPending6;let box=$('syncConflicts6');if(box)box.textContent=syncPending6?.conflicts?.length?'Conflit : '+syncPending6.conflicts.join(', '):syncPending6?'Modifications distantes prêtes à appliquer. Les données locales ne sont pas écrasées automatiquement.':''}
function renderSyncExpert6(){
 let el=document.createElement('section');el.className='v6card';el.id='continuityExpert6';
 el.innerHTML='<h2>Continuity · PC &amp; iPhone</h2><p>Synchronise tracés, préférences, journal, playbook et profils Guardian sur le serveur privé. Aucun jeton, mot de passe ni flux brut MT5 n’est synchronisé. Les valeurs saisies dans les profils Guardian font partie de l’espace de travail.</p><label><input id="syncEnable6" type="checkbox" '+(syncPrefs6().enabled?'checked':'')+' '+(syncKey6()?'':'disabled')+'> Synchroniser automatiquement les modifications locales</label><div class="expertActions6"><button id="syncNow6" '+(syncKey6()?'':'disabled')+'>Synchroniser maintenant</button></div><p id="syncStatus6" role="status"></p><div id="syncReview6" hidden><p id="syncConflicts6"></p><button id="syncApply6">Appliquer les modifications distantes</button><button id="syncLocal6">Conserver mes valeurs en conflit</button><button id="syncRemote6">Utiliser les valeurs du serveur en conflit</button></div><small>Les changements distants sont appliqués après validation et rechargement. Toute donnée concurrente est protégée par un contrôle de révision.</small>';
 $('view').append(el);
 $('syncEnable6').onchange=e=>{let p=syncPrefs6();p.enabled=e.target.checked;syncStore6(p);syncMessage6=p.enabled?'Synchronisation activée':'Synchronisation désactivée';if(p.enabled)syncRun6();else syncStatus6()};
 $('syncNow6').onclick=()=>syncRun6(true);
 $('syncApply6').onclick=()=>syncRun6(true,'apply');
 $('syncLocal6').onclick=()=>{if(confirm('Conserver les versions locales pour les clés en conflit ?'))syncRun6(true,'local')};
 $('syncRemote6').onclick=()=>{if(confirm('Remplacer les clés en conflit par les versions du serveur ?'))syncRun6(true,'remote')};
 syncStatus6()
}
async function syncRun6(manual=false,choice=null){
 if(syncBusy6||!session4||demo||!syncKey6()||(!manual&&!syncPrefs6().enabled))return;
 syncBusy6=true;lastSync6=Date.now();const s=session4,k=syncKey6();try{
  let pref=syncPrefs6(),local=localWorkspace6(),remote=await api6('/sync',{},s);if(remote.version!==4||!remote.data||!Number.isInteger(remote.revision))throw Error('Sauvegarde serveur invalide');
  if(k!==syncKey6())return;
  let merged=Expert6.merge(pref.base,local,remote.data),conflicts=merged.conflicts,proposed=merged.data;
  if(conflicts.length&&(choice==='local'||choice==='remote')){
   let from=choice==='local'?local:remote.data;for(let key of conflicts){if(from[key]!==undefined)proposed[key]=from[key];else delete proposed[key]}conflicts=[]
  }
  if(conflicts.length){syncPending6={conflicts};syncMessage6='Conflit de modifications · choix requis';return}
  let localDiff=!sameWorkspace6(local,proposed),remoteDiff=!sameWorkspace6(remote.data,proposed);
  if(localDiff&&!choice){syncPending6={conflicts:[]};syncMessage6='Modifications distantes disponibles · appliquer dans Système';return}
  if(!sameWorkspace6(local,localWorkspace6()))throw Error('Modifications locales pendant la lecture : réessayer');
  // Validate remote values using the established local restore validator before committing.
  const sandbox=new Map(),tmp={length:0,key:()=>null,getItem:k=>sandbox.get(k)??null,setItem:(k,v)=>sandbox.set(k,v),removeItem:k=>sandbox.delete(k)};
  Continuity4.restore(tmp,{version:4,data:proposed});
  if(remoteDiff){let saved=await api6('/sync',{method:'POST',body:{version:4,revision:remote.revision,data:proposed}},s);if(!sameWorkspace6(saved.data,proposed))throw Error('Réponse de synchronisation incohérente')}
  if(localDiff){
   if(!sameWorkspace6(local,localWorkspace6()))throw Error('Nouveau changement local : serveur conservé, réessayer avant application');
   if(!choice)throw Error('Validation requise');
   writeJSON6('aurelis-sync-recovery',local);
   Continuity4.restore(localStorage,{version:4,data:proposed});
   for(let key of Object.keys(local))if(!(key in proposed))localStorage.removeItem(key);
  }
  syncStore6({...pref,base:proposed});syncPending6=null;syncMessage6='Synchronisé · '+new Date().toLocaleTimeString();
  if(localDiff){storeSession6(s.token);location.reload()}
 }catch(e){syncMessage6=e.message; if(e.status===409)syncPending6={conflicts:[]};}finally{syncBusy6=false;syncStatus6()}
}
setInterval(()=>{if(!document.hidden&&!replay&&idle6()&&Date.now()-lastSync6>6000)syncRun6()},2000);
window.addEventListener('load',async()=>{
 if(location.origin==='http://127.0.0.1:8765' && /^#pair=[0-9]{8}$/.test(location.hash)){
  const code=location.hash.slice(6);
  history.replaceState(null,'',location.pathname);
  try{
   const r=await fetch('/pair',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code}),cache:'no-store'});
   const x=await r.json();
   if(!r.ok)throw Error(x.detail||'Code refusé');
   await connect6(x.token);
  }catch(e){alert('Connexion automatique impossible — '+e.message+' · Relancez le serveur AURELIS.')}
  return;
 }
 const token=storedSession6();
 if(token&&validOrigin6()){connect6(token).catch(()=>{})}
});
