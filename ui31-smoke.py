from playwright.sync_api import sync_playwright
from pathlib import Path
import re,base64,json
W=Path(__file__).resolve().parent.parent/'WEB'
OUT=Path(__file__).resolve().parent/'captures-ui'
OUT.mkdir(exist_ok=True)
s=(W/'index.html').read_text()
s=re.sub(r'<script src="([^"?]+)(?:\?[^\"]*)?"></script>',lambda m:'<script>'+ (W/m[1]).read_text()+'</script>',s)
css=(W/'liquid31.css').read_text()
def data(name): return 'data:'+('image/svg+xml' if name.endswith('.svg') else 'image/png')+';base64,'+base64.b64encode((W/name).read_bytes()).decode()
css=css.replace("art-waves.svg",data('art-waves.svg'))
s=s.replace('<link rel="stylesheet" href="liquid31.css">','<style>'+css+'</style>')
# local assets rendered inline in this isolated browser-only test
s=s.replace('src="icon-192.png"','src="'+data('icon-192.png')+'"')
s=s.replace('src="art-${type}.svg"','src="${'+json.dumps({k:data('art-'+k+'.svg') for k in ['orb','brain','shield']})+'[type]}"')
# do not register service worker at about:blank; preserve actual runtime otherwise
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=__import__('os').environ.get('CHROMIUM_PATH','/usr/bin/chromium'),args=['--no-sandbox']); c=b.new_context(viewport={'width':1536,'height':864}); pg=c.new_page();errors=[];pg.on('pageerror',lambda e: errors.append(str(e)));pg.set_content(s,wait_until='load');pg.wait_for_timeout(200);pg.screenshot(path=str(OUT/'accueil.png'));print('home',pg.title(),pg.locator('.lgcard').count(),pg.evaluate('document.documentElement.scrollWidth'),errors,flush=True)
 for i in [1,2,3,4,6,5]:
  pg.locator(f'#nav [data-lggo="{i}"]').click(timeout=5000);pg.wait_for_timeout(100);print('page',i,'sections',pg.locator('#view section').count(),'overflow',pg.evaluate('document.documentElement.scrollWidth'),errors,flush=True);pg.screenshot(path=str(OUT/f'page{i}.png'));
 pg.locator('[data-lglayout="4"]').click(timeout=5000);pg.wait_for_timeout(300);print('frames',len(pg.frames),errors,flush=True)
 pg.locator('[data-lgmax="0"]').click();print('visible windows',pg.locator('.lgwindow:visible').count(),flush=True);pg.locator('[data-lgmax="0"]').click();print('restored',pg.locator('.lgwindow:visible').count(),flush=True)
 pg.locator('[data-lglayout="1"]').click();pg.locator('#mfull').click();pg.wait_for_timeout(100);print('expanded',pg.locator('#marketpanel.expanded').count(),errors,flush=True);pg.screenshot(path=str(OUT/'marches.png'));
 m=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True);mp=m.new_page();mp.on('pageerror',lambda e:errors.append(str(e)));mp.set_content(s,wait_until='load');mp.screenshot(path=str(OUT/'mobile.png'));print('mobile',mp.evaluate('({w:innerWidth,sw:document.documentElement.scrollWidth})'),mp.locator('#nav').bounding_box(),flush=True);mp.locator('#nav [data-lggo="5"]').click(timeout=5000);mp.screenshot(path=str(OUT/'mobile-marches.png'));print('mobile market',mp.locator('canvas').bounding_box(),errors,flush=True);b.close()
