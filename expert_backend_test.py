"""Simulated MT5 API tests; no Windows connection, orders or real broker involved."""
import os,sys,types,tempfile,importlib.util,time,unittest
from types import SimpleNamespace as N
from pathlib import Path
from fastapi.testclient import TestClient
MT=types.ModuleType('MetaTrader5')
for i,n in enumerate(('M1','M5','M15','M30','H1','H4','D1')):setattr(MT,'TIMEFRAME_'+n,i)
MT.ACCOUNT_TRADE_MODE_DEMO=0;MT.POSITION_TYPE_BUY=0;MT.ORDER_TYPE_BUY=0;MT.ORDER_TYPE_SELL=1
sys.modules['MetaTrader5']=MT
TOKEN='a'*64
os.environ['AURELIS_TOKEN']=TOKEN;os.environ['AURELIS_DEMO_LOGIN']='123'
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('bridge_expert',ROOT/'PC'/'server.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Fake:
    def __init__(self):
        self.price=3810.0;self.age=0;self.fail=False;self.account_mode=0;self.server='MetaQuotes-Demo';self.login=123;self.index=0
        self.base=int(time.time())//900*900
    def account(self):
        return N(balance=10000,equity=9999,margin_free=9800,profit=-1,margin=200,margin_level=5000,currency='USD',server=self.server,trade_mode=self.account_mode,login=self.login)
    def catalog(self):
        return [N(name='XAUUSD.x',description='Gold',visible=True,digits=2),N(name='EURUSD.a',description='Euro',visible=True,digits=5),N(name='GBPUSD',description='Pound',visible=False,digits=5)]
    def bars(self,s,tf,start,count):
        if self.fail:return None
        period=(60,300,900,1800,3600,14400,86400)[tf]
        t=self.base//period*period+self.index*period
        p=self.price if s=='XAUUSD.x' else 1.12345 if s=='EURUSD.a' else 1.3
        step=.1 if s=='XAUUSD.x' else .00001
        result=[]
        for i in range(count):
            n=count-1-i+start
            v=p if n==0 else (3800 if s=='XAUUSD.x' else p)-n*step
            result.append(dict(time=t-n*period,open=v-step,high=v+step,low=v-2*step,close=v,tick_volume=100))
        return result
    def tick(self,s):
        if self.fail:return None
        p=self.price if s=='XAUUSD.x' else 1.12345 if s=='EURUSD.a' else 1.3
        return N(bid=p,ask=p+(0.2 if s=='XAUUSD.x' else .0001),last=0,time_msc=m.now_ms()-self.age)
    def install(self):
        m.initialize_demo=lambda:None;m.connected=False;m.catalog_cache=(0,[]);m.watch_cache.clear()
        MT.shutdown=lambda:None;MT.terminal_info=lambda:N(path=str(m.TERMINAL.parent),connected=True);MT.account_info=self.account
        MT.symbols_get=self.catalog;MT.symbol_select=lambda *a:True;MT.copy_rates_from_pos=self.bars;MT.symbol_info_tick=self.tick;MT.symbol_info=lambda s:N(chart_mode=0)
        MT.positions_get=lambda:[N(symbol='XAUUSD.x',type=0,volume=.1,price_current=3810.,price_open=3800.,sl=3800.,tp=3900.,profit=10.),N(symbol='EURUSD.a',type=1,volume=.1,price_current=1.1,price_open=1.2,sl=0,tp=1.,profit=20.)]
        MT.order_calc_profit=lambda side,s,v,p,sl:(sl-p)*10 if side==0 else (p-sl)*10

class ExpertTests(unittest.TestCase):
    def setUp(self):
        self.fake=Fake();self.fake.install();self.tmp=tempfile.TemporaryDirectory(dir=ROOT);m.STATE_DIR=Path(self.tmp.name);m.STATE=m.STATE_DIR/'state.json';self.c=TestClient(m.app);self.h={'Authorization':'Bearer '+TOKEN}
    def tearDown(self):self.c.close();self.tmp.cleanup()
    def get(self,p):return self.c.get(p,headers=self.h)
    def test_deals(self):
        MT.history_deals_get=lambda start,end:[N(type=2),N(type=1,ticket=123,symbol='XAUUSD',time_msc=99,entry=1,price=3800,volume=.1,profit=10,swap=-1,commission=-2,fee=0)]
        self.assertEqual(self.c.get('/deals').status_code,401)
        r=self.get('/deals')
        self.assertEqual(r.json()['total'],1)
        self.assertEqual(r.json()['deals'][0]['net'],7)
        self.assertIn('no-store',r.headers['cache-control'])
        self.fake.account_mode=2
        self.assertEqual(self.get('/deals').status_code,403)
        
    def test_local_version(self):
        r=TestClient(m.app).get('/version')
        self.assertEqual(r.json(),{'app':'AURELIS','version':'6.2.3'})
        self.assertIn('no-store',r.headers['cache-control'])

    def test_auth(self):
        for p in ['/catalog','/account','/quote','/snapshot','/watch','/analysis','/sync']:
            self.assertEqual(self.c.get(p).status_code,401)
        self.assertEqual(self.c.post('/sync',json={}).status_code,401)
    def test_snapshot_and_quote_alias(self):
        x=self.get('/snapshot?symbol=XAUUSD').json();self.assertEqual(x['symbol'],'XAUUSD.x');self.assertEqual(len(x['bars']),360);self.assertEqual(x['forming']['t'],x['bars'][-1]['t']+900)
        q=self.get('/quote?symbol=XAUUSD.x').json();self.assertTrue(q['use_bid']);self.assertEqual(q['closed_t'],x['bars'][-1]['t']);self.assertEqual(q['bar']['c'],3810.)
        self.fake.price=3814.25;self.assertEqual(self.get('/quote?symbol=XAUUSD.x').json()['bar']['c'],3814.25)
    def test_watch_and_unavailable(self):
        x=self.get('/watch?symbols=XAUUSD,EURUSD,DOESNOTEXIST').json()['quotes'];self.assertEqual(x[1]['symbol'],'EURUSD.a');self.assertEqual(x[1]['digits'],5);self.assertIn('error',x[2]);self.assertEqual(self.get('/snapshot?symbol=NO').status_code,404)
    def test_switch_refused(self):
        self.fake.server='GoatFunded';self.assertEqual(self.get('/quote').status_code,403)
        self.fake.server='MetaQuotes-Demo';self.fake.account_mode=2;self.assertEqual(self.get('/account').status_code,403)
        self.fake.account_mode=0;self.fake.login=124;self.assertEqual(self.get('/catalog').status_code,403)
    def test_mid_read_account_switch(self):
        orig=MT.symbol_info_tick
        def switch(s):self.fake.login=999;return orig(s)
        MT.symbol_info_tick=switch;self.assertEqual(self.get('/quote').status_code,403)
    def test_risk_unknown(self):
        x=self.get('/account').json();self.assertEqual(x['risk'],{'known_to_stop':100.,'unknown_positions':1});self.assertIsNone(x['positions'][1]['risk_to_stop'])
    def test_sync_conflict_and_no_credentials(self):
        data={'aurelis-journal':'[]'};p={'version':4,'revision':0,'data':data};r=self.c.post('/sync',headers=self.h,json=p);self.assertEqual(r.json()['revision'],1);self.assertEqual(self.get('/sync').json()['data'],data);self.assertEqual(self.c.post('/sync',headers=self.h,json=p).status_code,409);p.update(revision=1,data={'token':'secret'});self.assertEqual(self.c.post('/sync',headers=self.h,json=p).status_code,400);self.assertEqual(self.get('/sync').headers['cache-control'],'no-store, private')
    def test_pair_single_use(self):
        x=self.c.post('/pair-code',headers=self.h).json();self.assertRegex(x['code'],r'^\d{8}$');self.assertEqual(self.c.post('/pair',json={'code':x['code']}).json()['token'],TOKEN);self.assertEqual(self.c.post('/pair',json={'code':x['code']}).status_code,401)
    def test_pair_attempt_limit(self):
        code=self.c.post('/pair-code',headers=self.h).json()['code'];wrong='00000000' if code!='00000000' else '11111111'
        for i in range(5):self.assertEqual(self.c.post('/pair',json={'code':wrong}).status_code,401)
        self.assertEqual(self.c.post('/pair',json={'code':code}).status_code,401)
    def test_analysis(self):
        x=self.get('/analysis?symbol=XAUUSD').json();self.assertEqual(set(x['frames']),{'15','60','240'});self.assertEqual(len(x['frames']['60']['bars']),160)
if __name__=='__main__':unittest.main(verbosity=2)
