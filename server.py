import os, secrets, threading
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import MetaTrader5 as mt5
TOKEN=os.environ['AURELIS_TOKEN']; ORIGIN=os.getenv('AURELIS_ORIGIN','http://127.0.0.1:8765'); SYMBOL=os.getenv('AURELIS_SYMBOL','XAUUSD')
if len(TOKEN)<32: raise RuntimeError('Token too short')
app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(CORSMiddleware,allow_origins=[ORIGIN],allow_methods=['GET'],allow_headers=['Authorization'])
lock=threading.Lock()
@app.get('/snapshot')
def snapshot(tf:int=15,symbol:str=SYMBOL,authorization:str=Header(default='')):
    if not secrets.compare_digest(authorization,'Bearer '+TOKEN): raise HTTPException(401)
    frames={1:mt5.TIMEFRAME_M1,5:mt5.TIMEFRAME_M5,15:mt5.TIMEFRAME_M15,30:mt5.TIMEFRAME_M30,60:mt5.TIMEFRAME_H1,240:mt5.TIMEFRAME_H4,1440:mt5.TIMEFRAME_D1}
    if tf not in frames: raise HTTPException(400)
    with lock:
        if not mt5.initialize(): raise HTTPException(503,'MT5 unavailable')
        try:
            if not mt5.symbol_select(symbol,True):
                alt = {'XAUUSD.x':'XAUUSD','XAUUSD':'XAUUSD.x'}.get(symbol)
                if not alt or not mt5.symbol_select(alt,True): raise HTTPException(503,'Symbol unavailable')
                symbol=alt
            a=mt5.account_info(); p=mt5.positions_get(); b=mt5.copy_rates_from_pos(symbol,frames[tf],1,360)
            if a is None or p is None or b is None or len(b)<60: raise HTTPException(503,'Incomplete data')
            return {'symbol':symbol,'symbols':[x.name for x in (mt5.symbols_get() or []) if x.visible],'account':{k:getattr(a,k) for k in ('balance','equity','margin_free','currency','server')},'positions':[{'symbol':x.symbol,'volume':x.volume,'profit':x.profit} for x in p],'bars':[dict(t=int(x['time']),o=float(x['open']),h=float(x['high']),l=float(x['low']),c=float(x['close']),v=int(x['tick_volume'])) for x in b]}
        finally: mt5.shutdown()

# Local UI, same origin as authenticated API.
from pathlib import Path
from fastapi.staticfiles import StaticFiles
web = Path(__file__).resolve().parent.parent / "WEB"
if web.is_dir():
    app.mount("/", StaticFiles(directory=str(web), html=True), name="web")
