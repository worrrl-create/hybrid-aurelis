"""Chromium PC / mobile viewport + actual FastAPI routes with fake MT5.
No real MT5, Windows or Tailscale required for these tests.
"""
from pathlib import Path
from urllib.parse import urlsplit
import json,tempfile
from playwright.sync_api import sync_playwright
from fastapi.testclient import TestClient
from expert_backend_test import Fake,m,TOKEN,ROOT
fake=Fake();fake.install()
tmp=tempfile.TemporaryDirectory(dir=ROOT);m.STATE_DIR=Path(tmp.name);m.STATE=m.STATE_DIR/'state.json'
client=TestClient(m.app)
captures=ROOT.parent/'captures';captures.mkdir(exist_ok=True)
def route(r):
    req=r.request;u=urlsplit(req.url)
    # No external network; fulfill app HTTP/HTTPS origin through the actual bridge in-process.
    path=u.path+('?' +u.query if u.query else '')
    headers={k:v for k,v in req.headers.items() if k.lower() not in ('host','content-length','accept-encoding')}
    x=client.request(req.method,path,headers=headers,content=req.post_data or None)
    r.fulfill(status=x.status_code,headers={k:v for k,v in x.headers.items() if k.lower() not in ('content-encoding','content-length','transfer-encoding')},body=x.content)
def go(p,n):
    p.evaluate('(n)=>{page=n;expanded=false;render()}',n)
def wait(p,expr):p.wait_for_function(expr,timeout=14000)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    errors=[]
    pc=browser.new_context(viewport={'width':1536,'height':864},service_workers='block')
    mobile=browser.new_context(**pw.devices['iPhone 13'],service_workers='block')
    for ctx in (pc,mobile):ctx.route('**/*',route)
    p=pc.new_page();p.on('pageerror',lambda e:errors.append(str(e)));p.goto('http://127.0.0.1:8765/')
    p.wait_for_selector('.aw6row');p.screenshot(path=str(captures/'Accueil-PC.png'),full_page=False)
    go(p,4);p.evaluate("settingsTab='Connexion MT5';render()")
    p.locator('#bridgetoken').fill(TOKEN);p.locator('#bridgeconnect').click()
    wait(p,"!!session4 && bridge?.symbol==='XAUUSD.x' && !demo")
    go(p,5);wait(p,"document.querySelector('#liveStatus6')?.textContent.startsWith('LIVE')")
    assert p.evaluate("current4().at(-1).c!==displayPrice6(current4())")
    img=p.locator('#market').evaluate('c=>c.toDataURL()');fake.price=3814.25
    wait(p,"document.querySelector('.quoteValue33 strong')?.textContent.replace(/\\s/g,'')==='3814,25'")
    assert p.locator('#market').evaluate('c=>c.toDataURL()')!=img
    p.screenshot(path=str(captures/'Marches-PC.png'))
    print('PASS PC : cotations successives, graphique et barre de prix actualisés')
    fake.age=60000;wait(p,"document.querySelector('#liveStatus6')?.textContent.includes('tick ancien')")
    assert p.evaluate("!freshLive6()");fake.age=0;wait(p,"!!freshLive6()")
    fake.index=1;wait(p,"!!freshLive6() && +current4().at(-1).t/1000===liveQuote6.closed_t")
    p.locator('#assetFull33').select_option('EURUSD.a')
    wait(p,"bridge?.symbol==='EURUSD.a' && !!freshLive6()")
    assert p.evaluate('precisionDigits()')==5
    print('PASS tick ancien, reprise, changement de bougie et symbole à suffixe')
    go(p,0);wait(p,"liveWatch6.size>=2")
    assert p.locator('[data-aw6asset="EURUSD.a"] .aw6quote strong').inner_text()!='—'
    go(p,3);wait(p,"document.querySelector('#gLiveMetrics6')?.textContent.includes('Positions sans risque calculable')")
    for k,v in {'initial':'10000','day':'10000','daily':'500','total':'1000','date':'2026-12-17'}.items():p.locator('#gExpert_'+k).fill(v)
    p.locator('#gSaveExpert6').click();assert 'Risque incomplet' in p.locator('#gLiveResult6').inner_text()
    p.screenshot(path=str(captures/'Guardian-PC.png'))
    print('PASS actifs suivis + Guardian avec position sans stop')
    go(p,4);p.evaluate("settingsTab='Connexion MT5';render()")
    p.locator('#pairNew6').click();wait(p,"/Code : \\d{8}/.test(document.querySelector('#pairOutput6')?.textContent)")
    code=p.locator('#pairOutput6').inner_text().split('Code : ')[1][:8]
    q=mobile.new_page();q.on('pageerror',lambda e:errors.append(str(e)));q.goto('https://aurelis-test.ts.net/')
    q.wait_for_selector('.aw6row');assert q.evaluate("document.documentElement.dataset.edition")=='mobile'
    q.screenshot(path=str(captures/'Accueil-iPhone.png'))
    go(q,4);q.evaluate("settingsTab='Connexion MT5';render()");q.locator('#pairInput6').fill(code);q.locator('#pairAccept6').click()
    wait(q,"!!session4 && !!bridge?.symbol && !demo")
    go(q,5);wait(q,"!!freshLive6()")
    q.screenshot(path=str(captures/'Marches-iPhone.png'))
    assert q.locator('#market').is_visible();assert q.evaluate('document.documentElement.scrollWidth <= innerWidth+2')
    q.locator('#moptions').click();assert q.locator('#tfLive6').is_visible();q.locator('#closeLive6').click()
    print('PASS iPhone simulé : association unique, cotations et réglages tactiles')
    # Both devices edit local storage and exercise authenticated revision sync.
    go(p,4);p.evaluate("localStorage.setItem('aurelis-journal',JSON.stringify([{title:'Test PC',note:'Note privée'}]))")
    p.locator('#syncNow6').click();wait(p,"document.querySelector('#syncStatus6')?.textContent.startsWith('Synchronisé')")
    go(q,4);q.locator('#syncNow6').click();wait(q,"!!syncPending6")
    # First connection may have independent market preferences; explicit keep server on conflicting keys.
    q.on('dialog',lambda d:d.accept());q.locator('#syncRemote6').click()
    wait(q,"JSON.parse(localStorage.getItem('aurelis-journal')||'[]')[0]?.title==='Test PC'")
    print('PASS synchronisation PC vers iPhone, avec choix explicite en cas de conflit')
    assert not errors,errors
    browser.close()
client.close();tmp.cleanup()
