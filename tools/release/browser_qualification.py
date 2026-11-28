"""Actual FR/EN x dark/light acceptance; never treats missing audio as success."""
import os,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parents[2];O=Path(os.getenv('R6_BROWSER_OUTPUT',str(R/'.private/r6/browser')));O.mkdir(parents=True,exist_ok=True);(O/'screenshots').mkdir(exist_ok=True)
URL=os.getenv('R6_GUI_URL','http://127.0.0.1:8501');errors=[];external=[];checks=[]
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(R/'.private/r6/browsers'))
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,chromium_sandbox=True);page=browser.new_page(viewport={'width':1600,'height':1100});page.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  if r.request.url.startswith((URL,URL.replace('http:','ws:'),'data:','blob:','about:')):r.continue_()
  else:external.append(r.request.url);r.abort()
 page.route('**/*',route);page.goto(URL);page.get_by_test_id('stSidebar').get_by_text('Mode Expert',exact=True).click();page.get_by_role('heading',name='01 · Vue générale',exact=True).wait_for(timeout=45000)
 for lang in ('FR','EN'):
  if lang=='EN':page.get_by_test_id('stSidebar').get_by_role('combobox').first.click();page.get_by_role('option',name='EN',exact=True).click();time.sleep(.7)
  for theme in (0,1):
   page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(0).locator('label').nth(theme).click();time.sleep(.5)
   for section in range(12):
    page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2).locator('label').nth(section).click();time.sleep(.9)
    ex=page.get_by_test_id('stException').all_text_contents();assert not ex,ex
    checks.append({'language':lang,'theme':['dark','light'][theme],'section':section+1,'exceptions':ex})
    if section in (0,2,6,7,10):page.screenshot(path=str(O/'screenshots'/f'{lang}_{section+1:02d}_{theme}.png'),full_page=True)
    if section==6:
     audio=page.locator('audio').first;audio.evaluate('(a)=>a.play()');time.sleep(.4);result=audio.evaluate('(a)=>({time:a.currentTime,paused:a.paused,error:a.error?.message})');audio.evaluate('(a)=>a.pause()');assert result['time']>0 and not result['error'];checks.append({'language':lang,'theme':theme,'audio':result})
   color=page.get_by_test_id('stSidebar').evaluate('(e)=>getComputedStyle(e).backgroundColor');assert color==('rgb(30, 33, 36)' if theme==0 else 'rgb(232, 232, 229)'),color
 browser.close()
result={'verdict':'PASS','checks':checks,'page_errors':errors,'external_requests':external};(O/'browser_matrix.json').write_text(json.dumps(result,indent=2));assert not errors and not external
