# execute prefix from isolated UI smoke harness (source inline, no network)
from pathlib import Path
exec(Path(__file__).with_name('ui31-smoke.py').read_text().split('with sync_playwright() as p:')[0])
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=__import__('os').environ.get('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox']);c=b.new_context(viewport={'width':1536,'height':864});pg=c.new_page();pg.set_default_timeout(4000);errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.set_content(s);pg.locator('#nav [data-lggo="5"]').click();pg.locator('#mfull').click();pg.locator('#mind').click()
 for k in ['RSI14','ATR','MACD','Bollinger','VWAP','SMA50']:
  # render reconstructs panel; open before selecting if hidden
  if not pg.locator('#indpanel').is_visible():pg.locator('#mind').click()
  pg.locator(f'[data-ind="{k}"]').click()
 if pg.locator('#indpanel').is_visible():pg.locator('#mind').click()
 pg.locator('#group25').click()
 cv=pg.locator('#market');bb=cv.bounding_box();print('canvas full',bb)
 def click_tool(tool,points):
  pg.locator(f'[data-tool="{tool}"]').click();cv=pg.locator('#market');bb=cv.bounding_box()
  for x,y in points:cv.click(position={'x':bb['width']*x,'y':bb['height']*y})
 click_tool('rect',[(.13,.37),(.29,.44)]);print('rect',pg.evaluate('marks.map(x=>x.type)'))
 click_tool('trend',[(.16,.45),(.67,.26)]);click_tool('fib',[(.63,.19),(.80,.42)]);click_tool('headshoulders',[(.31,.27),(.37,.35),(.43,.17),(.49,.35),(.55,.27)]);print('marks',pg.evaluate('marks.map(x=>({type:x.type,points:[x.a,x.b,x.c,x.d,x.e].filter(Boolean).length}))'))
 pg.locator('#mstyle31').click();pg.locator('#styleWidth31').select_option('3');pg.locator('#styleDash31').select_option('dash');pg.locator('#styleApply31').click();print('style',pg.evaluate('marks.at(-1)?.style'))
 pg.screenshot(path=str(OUT/'traces.png'));print('errors',errs)
 # load each of the same four source pages in sandboxed srcdoc, substitute the normal URL query solely for this test
 pg.locator('#mfull').click();pg.locator('[data-lglayout="4"]').click();pg.wait_for_timeout(200)
 for i,a in enumerate(['XAUUSD','EURUSD','NAS100','BTCUSD']):
  child=s.replace("const params=new URLSearchParams(location.search)",f"const params=new URLSearchParams('module=5&embed=1&slot={i}&asset={a}')").replace("const slot31=new URLSearchParams(location.search).get('slot')",f"const slot31='{i}'")
  pg.locator('.lgwindow iframe').nth(i).evaluate('(el, html)=>el.srcdoc=html',child)
 pg.wait_for_timeout(500)
 print('iframe canvases',[(f.url,f.locator('canvas').count()) for f in pg.frames]); print('iframe assets',[f.locator('.mhead b').text_content() if f.locator('.mhead b').count() else None for f in pg.frames]); pg.screenshot(path=str(OUT/'workspace.png'));
 # independently change first iframe TF and ensure others unaffected
 f=pg.frame_locator('.lgwindow iframe').nth(0);f.locator('#mtf').select_option('60');print('tf first',f.locator('#mtf').input_value(),'tf second',pg.frame_locator('.lgwindow iframe').nth(1).locator('#mtf').input_value()); print('errors',errs)
 b.close()
