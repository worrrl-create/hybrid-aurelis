"""AURELIS Live Expert: read-only dedicated MetaQuotes-Demo bridge.
The HTTP listener is loopback-only; a private HTTPS reverse proxy may reach it.
No account login, order sending, or terminal configuration operations.
"""
import json, math, os, re, secrets, threading, time
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.staticfiles import StaticFiles
import MetaTrader5 as mt5

TERMINAL = Path(r'C:\Program Files\MetaTrader 5\terminal64.exe')
TOKEN = os.environ['AURELIS_TOKEN']
DEMO_LOGIN = int(os.environ['AURELIS_DEMO_LOGIN'])
if len(TOKEN) < 32 or DEMO_LOGIN <= 0:
    raise RuntimeError('Configuration invalide')
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
lock = threading.RLock()
sync_lock = threading.Lock()
pair_lock = threading.Lock()
pair_state = {'code':None,'expires':0.,'attempts':0}
connected = False
catalog_cache = (0, [])
watch_cache = {}
FRAMES = {n:getattr(mt5,'TIMEFRAME_'+k) for n,k in [(1,'M1'),(5,'M5'),(15,'M15'),(30,'M30'),(60,'H1'),(240,'H4'),(1440,'D1')]}
API = {'/deals','/version','/snapshot','/quote','/catalog','/watch','/account','/analysis','/sync','/pair','/pair-code'}
STATE_DIR = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Aurelis' / 'workspace'
STATE = STATE_DIR / f'demo-{DEMO_LOGIN}.json'
SYMBOL = re.compile(r'^[\w.#-]{1,32}$',re.ASCII)
STORE_KEY = re.compile(r'^aurelis(?:31-(?:layout|tiles)|-(?:candle5|6-(?:focus|profiles|glass|alerts)|41-(?:level|profile)|journal|research|assets|playbook20|guardian21|trades21|31-layout|31-tiles|4-density|4-hud|(?:market-v09|panes25)(?:-slot[0-3])?|(?:draw-v(?:07|12)|live-v12|anchor4)-[\w.#:\-]+|live-guardian))$', re.ASCII)

@app.middleware('http')
async def no_cache(request:Request, call_next):
    response = await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Frame-Options']='DENY' if request.url.path in API else 'SAMEORIGIN'
    if request.url.path in API:
        response.headers['Cache-Control']='no-store, private'
    return response

@app.get('/version')
def local_version():
    return {'app':'AURELIS','version':'6.2.3'}

def now_ms(): return int(time.time()*1000)

def auth(value):
    if not isinstance(value,str) or not secrets.compare_digest(value.encode(), ('Bearer '+TOKEN).encode()):
        raise HTTPException(401,'Jeton de session invalide ou expire')

def check_terminal():
    info=mt5.terminal_info()
    if info is None or not getattr(info,'path',None):
        raise HTTPException(503,'Terminal non identifiable')
    if os.path.normcase(os.path.realpath(info.path)) != os.path.normcase(os.path.realpath(TERMINAL.parent)):
        raise HTTPException(403,'Mauvais terminal MT5 : lecture refusee')
    a=mt5.account_info()
    if a is None:
        raise HTTPException(503,'Compte demo indisponible')
    if a.server!='MetaQuotes-Demo' or a.trade_mode!=mt5.ACCOUNT_TRADE_MODE_DEMO or a.login!=DEMO_LOGIN:
        raise HTTPException(403,'Seul le compte MetaQuotes-Demo choisi est autorise')
    if not getattr(info,'connected',False):
        raise HTTPException(503,'Terminal demo deconnecte')
    return a

def initialize_demo():
    global connected
    if not TERMINAL.is_file():
        raise HTTPException(503,'Executable demo introuvable dans C:\\Program Files\\MetaTrader 5')
    if not connected:
        if not mt5.initialize(str(TERMINAL),timeout=10000,portable=False):
            raise HTTPException(503,'Connexion au terminal demo impossible')
        connected=True

def reset_connection():
    global connected
    if connected:
        mt5.shutdown()
    connected=False

def checked_read(fn):
    with lock:
        try:
            initialize_demo()
            a=check_terminal()
            answer=fn(a)
            check_terminal()
            return answer
        except HTTPException as e:
            if e.status_code==403 or e.status_code==503:
                reset_connection()
            raise

def verify_demo(): checked_read(lambda a:None)

def valid_symbol(s):
    if not SYMBOL.fullmatch(s): raise HTTPException(400,'Symbole invalide')
    return s

def catalog(force=False):
    global catalog_cache
    if force or not catalog_cache[1] or time.monotonic()-catalog_cache[0]>60:
        rows=mt5.symbols_get()
        if rows is None: raise HTTPException(503,'Catalogue MT5 indisponible')
        catalog_cache=(time.monotonic(),[{'name':x.name,'description':str(getattr(x,'description',''))[:160],
            'digits':max(0,min(10,int(getattr(x,'digits',2)))),'visible':bool(getattr(x,'visible',False))}
            for x in rows if SYMBOL.fullmatch(x.name)])
    return catalog_cache[1]

def resolve(symbol,rows):
    valid_symbol(symbol)
    names=[r['name'] for r in rows]
    if symbol in names: return symbol
    exact=[n for n in names if n.upper()==symbol.upper()]
    if len(exact)==1:return exact[0]
    # Only a unique explicit suffix match; never silently map different instruments.
    base=symbol.split('.')[0].split('_')[0].split('#')[0].upper()
    candidates=[n for n in names if n.upper()==base or any(n.upper().startswith(base+s) for s in ('.','_','#','-'))]
    if len(candidates)==1:return candidates[0]
    if len(candidates)>1:raise HTTPException(409,'Plusieurs symboles possibles : choisir le nom exact dans le catalogue')
    raise HTTPException(404,'Instrument absent du catalogue de ce courtier')

def select(symbol):
    actual=resolve(symbol,catalog())
    if not mt5.symbol_select(actual,True):
        raise HTTPException(422,'Instrument non activable dans MT5')
    return actual

def frame(tf):
    if tf not in FRAMES:raise HTTPException(400,'Periode non supportee')
    return FRAMES[tf]

def finite(v):
    try:
        v=float(v)
        return v if math.isfinite(v) else None
    except (TypeError,ValueError):return None

def bar(x):
    return dict(t=int(x['time']),o=float(x['open']),h=float(x['high']),l=float(x['low']),c=float(x['close']),v=int(x['tick_volume']))

def rate_rows(symbol,tf,start,count):
    b=mt5.copy_rates_from_pos(symbol,frame(tf),start,count)
    if b is None or len(b)==0:raise HTTPException(422,'Historique indisponible pour '+symbol+' · reessayer ou choisir une autre periode')
    rows=sorted((bar(x) for x in b),key=lambda x:x['t'])
    if any(not all(math.isfinite(x[k]) for k in ('o','h','l','c')) or x['l']<=0 or x['l']>min(x['o'],x['c']) or x['h']<max(x['o'],x['c']) or x['v']<0 or (i and x['t']<=rows[i-1]['t']) for i,x in enumerate(rows)):
        raise HTTPException(422,'Historique OHLC invalide')
    return rows

def tick_data(symbol):
    t=mt5.symbol_info_tick(symbol)
    if t is None or int(getattr(t,'time_msc',0))<=0:
        raise HTTPException(422,'Aucun tick recu pour '+symbol)
    bid,ask,last=(finite(getattr(t,k,None)) for k in ('bid','ask','last'))
    return {'bid':bid,'ask':ask,'last':last,'tick_ms':int(t.time_msc)}

def account_data(a):
    p=mt5.positions_get()
    if p is None:raise HTTPException(503,'Positions MT5 indisponibles')
    acc={k:getattr(a,k,None) for k in ('login','balance','equity','profit','margin','margin_free','margin_level','currency','server')}
    positions=[]
    risk=0.;unknown=0
    for x in p:
        sl=finite(getattr(x,'sl',None));current=finite(getattr(x,'price_current',None));risk_at_stop=None
        if sl is not None and sl>0 and current is not None and current>0:
            try:
                side=mt5.ORDER_TYPE_BUY if x.type==mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_SELL
                pnl=finite(mt5.order_calc_profit(side,x.symbol,x.volume,current,sl))
                if pnl is not None:risk_at_stop=max(0.,-pnl)
            except (AttributeError,RuntimeError,ValueError):pass
        if risk_at_stop is None:unknown+=1
        else:risk+=risk_at_stop
        positions.append({'ticket':str(getattr(x,'ticket','')),'symbol':x.symbol,'volume':finite(x.volume),'profit':finite(x.profit),
            'side':'BUY' if getattr(x,'type',None)==getattr(mt5,'POSITION_TYPE_BUY',0) else 'SELL',
            'sl':sl,'tp':finite(getattr(x,'tp',None)),'entry':finite(getattr(x,'price_open',None)),
            'current':current,'risk_to_stop':risk_at_stop})
    return {'account':acc,'positions':positions,'risk':{'known_to_stop':risk,'unknown_positions':unknown},'account_ms':now_ms()}

@app.post('/pair-code')
def pair_code(authorization:str=Header(default='')):
    auth(authorization)
    with pair_lock:
        pair_state.update(code=f'{secrets.randbelow(100_000_000):08d}',expires=time.monotonic()+120,attempts=0)
        return {'code':pair_state['code'],'expires_in':120}

@app.post('/pair')
async def pair(request:Request):
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>256:raise HTTPException(400,'Code invalide')
    try:
        x=json.loads(raw);code=x.get('code','')
    except (ValueError,TypeError,AttributeError):raise HTTPException(400,'Code invalide')
    if not isinstance(code,str) or not re.fullmatch(r'[0-9]{8}',code):
        raise HTTPException(400,'Code a 8 chiffres requis')
    with pair_lock:
        if not pair_state['code'] or time.monotonic()>=pair_state['expires'] or pair_state['attempts']>=5:
            raise HTTPException(401,'Code expire ou utilise ; generer un nouveau code depuis le PC')
        pair_state['attempts']+=1
        if not secrets.compare_digest(code,pair_state['code']):
            if pair_state['attempts']>=5:pair_state['code']=None
            raise HTTPException(401,'Code invalide')
        pair_state['code']=None
        return {'token':TOKEN}

@app.get('/catalog')
def get_catalog(authorization:str=Header(default='')):
    auth(authorization)
    return checked_read(lambda a:{'catalog':catalog(True),'server_ms':now_ms(),'login':a.login})

@app.get('/deals')
def recent_deals(authorization:str=Header(default='')):
    auth(authorization)
    def read(a):
        end=int(time.time())
        rows=mt5.history_deals_get(end-30*86400,end)
        if rows is None:raise HTTPException(503,'Historique MT5 indisponible')
        trades=sorted((d for d in rows if d.type in (0,1)),key=lambda d:d.time_msc,reverse=True)
        return {'total':len(trades),'currency':a.currency,'deals':[
          {'ticket':str(d.ticket),'symbol':d.symbol,'ts':d.time_msc,
           'side':'Achat' if d.type==0 else 'Vente',
           'kind':{0:'Entrée',1:'Sortie',2:'Inversion',3:'Clôture par position opposée'}.get(d.entry,'Exécution'),
           'price':finite(d.price),'volume':finite(d.volume),
           'net':finite(d.profit+d.swap+d.commission+d.fee)}
          for d in trades[:100]]}
    return checked_read(read)

@app.get('/account')
def get_account(authorization:str=Header(default='')):
    auth(authorization)
    return checked_read(account_data)

@app.get('/snapshot')
def snapshot(tf:int=15,symbol:str='XAUUSD',authorization:str=Header(default='')):
    auth(authorization);frame(tf);valid_symbol(symbol)
    def read(a):
        s=select(symbol)
        # One atomic rate window: historical closed bars and the forming bar agree.
        rows=rate_rows(s,tf,0,361)
        if len(rows)<2:raise HTTPException(422,'Historique insuffisant')
        data=account_data(a)
        return {**data,'symbol':s,'requested':symbol,'tf':tf,'symbols':[s],
            'bars':rows[:-1],'forming':rows[-1],'server_ms':now_ms()}
    return checked_read(read)

@app.get('/quote')
def quote(tf:int=15,symbol:str='XAUUSD',authorization:str=Header(default='')):
    auth(authorization);frame(tf);valid_symbol(symbol)
    def read(a):
        s=select(symbol);rows=rate_rows(s,tf,0,2)
        if len(rows)<2:raise HTTPException(422,'Deux bougies necessaires')
        tick=tick_data(s)
        info=mt5.symbol_info(s)
        use_bid=getattr(info,'chart_mode',None)==getattr(mt5,'SYMBOL_CHART_MODE_BID',0)
        return {'symbol':s,'tf':tf,'use_bid':use_bid,**tick,'closed_t':rows[-2]['t'],'closed_bar':rows[-2],
            'bar':rows[-1],'server_ms':now_ms()}
    return checked_read(read)

@app.get('/analysis')
def analysis(symbol:str='XAUUSD',authorization:str=Header(default='')):
    auth(authorization);valid_symbol(symbol)
    def read(a):
        s=select(symbol);out={}
        for tf in (15,60,240):
            try:
                rows=rate_rows(s,tf,1,160)
                out[str(tf)]={'bars':rows}
            except HTTPException as e:
                if e.status_code in (403,503):raise
                out[str(tf)]={'error':e.detail}
        return {'symbol':s,'frames':out,'server_ms':now_ms()}
    return checked_read(read)

@app.get('/watch')
def watch(tf:int=15,symbols:str='XAUUSD',authorization:str=Header(default='')):
    auth(authorization);frame(tf)
    names=list(dict.fromkeys(symbols.split(',')))
    if len(names)>20:raise HTTPException(400,'Maximum 20 actifs suivis')
    for s in names:valid_symbol(s)
    def read(a):
        result=[]
        for requested in names:
            try:
                s=select(requested);tick=tick_data(s)
                key=(s,tf);cached=watch_cache.get(key)
                if cached is None or time.monotonic()-cached[0]>10:
                    bars=rate_rows(s,tf,0,21)
                    if len(watch_cache)>250:watch_cache.clear()
                    watch_cache[key]=(time.monotonic(),bars)
                else:bars=cached[1]
                # Tick bid/last and chart bar are different price sources. Sparkline is bar close.
                info=next(x for x in catalog() if x['name']==s)
                result.append({'requested':requested,'symbol':s,'digits':info['digits'],**tick,
                    'closes':[x['c'] for x in bars],'bar_t':bars[-1]['t']})
            except HTTPException as e:
                if e.status_code in (403,503):raise
                result.append({'requested':requested,'error':e.detail})
        return {'tf':tf,'quotes':result,'server_ms':now_ms()}
    return checked_read(read)

def validate_workspace(data):
    if not isinstance(data,dict) or len(data)>1000:raise HTTPException(400,'Sauvegarde invalide')
    for k,v in data.items():
        if not STORE_KEY.fullmatch(k) or not isinstance(v,str) or len(v)>500000:
            raise HTTPException(400,'Cle de synchronisation non autorisee')
        if k=='aurelis-candle5':
            if v not in ('crystal','classic','contrast'):raise HTTPException(400,'Palette invalide')
        elif k!='aurelis-playbook20':
            try:json.loads(v)
            except (ValueError,TypeError):raise HTTPException(400,'Valeur JSON invalide')
    if len(json.dumps(data,ensure_ascii=False).encode())>1_500_000:raise HTTPException(413,'Espace de travail trop volumineux')

def read_workspace():
    if not STATE.exists():return {'version':4,'revision':0,'data':{},'updated_ms':None}
    try:
        x=json.loads(STATE.read_text(encoding='utf-8'));validate_workspace(x['data'])
        if x['version']!=4 or not isinstance(x['revision'],int):raise ValueError()
        return x
    except (OSError,ValueError,KeyError,TypeError,HTTPException):raise HTTPException(500,'Sauvegarde serveur illisible ; aucune ecriture effectuee')

@app.get('/sync')
def get_sync(authorization:str=Header(default='')):
    auth(authorization)
    with sync_lock:return read_workspace()

@app.post('/sync')
async def put_sync(request:Request,authorization:str=Header(default='')):
    auth(authorization)
    raw=bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw)>2_000_000:raise HTTPException(413,'Sauvegarde trop volumineuse')
    try:x=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(400,'Requete JSON invalide')
    if not isinstance(x,dict) or type(x.get('revision')) is not int or x.get('version')!=4:raise HTTPException(400,'Revision invalide')
    data=x.get('data');validate_workspace(data)
    with sync_lock:
        current=read_workspace()
        if x['revision']!=current['revision']:raise HTTPException(409,'Conflit de revision : telecharger avant de renvoyer')
        if data==current['data']:return current
        next_state={'version':4,'revision':current['revision']+1,'data':data,'updated_ms':now_ms()}
        STATE_DIR.mkdir(parents=True,exist_ok=True)
        tmp=STATE.with_suffix('.tmp')
        tmp.write_text(json.dumps(next_state,ensure_ascii=False),encoding='utf-8')
        os.replace(tmp,STATE)
        return next_state

@app.on_event('shutdown')
def shutdown():
    with lock:reset_connection()

web=Path(__file__).resolve().parent.parent/'WEB'
if web.is_dir():app.mount('/',StaticFiles(directory=str(web),html=True),name='web')
