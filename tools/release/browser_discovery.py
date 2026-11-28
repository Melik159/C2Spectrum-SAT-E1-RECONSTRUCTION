"""Real browser acceptance of the guided tour; run against a local test server."""
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(os.getenv('DISCOVERY_OUTPUT',str(ROOT/'.private/r6/discovery-browser')))
URL=os.getenv('DISCOVERY_URL','http://127.0.0.1:8501')
assert urlsplit(URL).hostname in ('127.0.0.1','localhost')
OUT.mkdir(parents=True,exist_ok=True)
(OUT/'screenshots').mkdir(exist_ok=True)
checks=[];errors=[];external=[];audio_checks=[]
titles=[('Du signal au message','From signal to message'),('Voir le signal IQ','See the IQ signal'),
        ('Retrouver les symboles','Recover the symbols'),('Réparer les erreurs','Correct the errors'),
        ('Voir les motifs des bits','See patterns in the bits'),('Séparer les 32 voies E1','Separate the 32 E1 timeslots'),
        ('Retrouver les services','Recover the services'),('Écouter le corpus vocal','Listen to the voice corpus'),
        ('Comprendre la portée des résultats','Understand the scope of the results')]

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,chromium_sandbox=True)
    for language in ('FR','EN'):
        for light in (False,True):
            context=browser.new_context(viewport={'width':1440,'height':1400})
            page=context.new_page()
            page.on('pageerror',lambda error:errors.append(str(error)))
            def route(r):
                if urlsplit(r.request.url).hostname not in ('127.0.0.1','localhost'):
                    external.append(r.request.url);r.abort()
                else:r.continue_()
            page.route('**/*',route)
            page.goto(URL)
            page.get_by_role('heading',name='Découverte',exact=True).wait_for(timeout=45000)
            side=page.get_by_test_id('stSidebar')
            if language=='EN':
                side.get_by_role('combobox').first.click();page.get_by_role('option',name='EN',exact=True).click()
                page.get_by_role('heading',name='Discovery',exact=True).wait_for()
            if light:
                side.get_by_text('Clair' if language=='FR' else 'Light',exact=True).click()
            for i,title in enumerate(titles):
                page.get_by_role('heading',name=title[language=='EN'],exact=True).wait_for()
                page.wait_for_timeout(300)
                expected_plots=[0,1,2,1,2,1,0,0,0][i]
                if expected_plots:
                    page.wait_for_function('''n => {
                        const plots = [...document.querySelectorAll('[data-testid="stPlotlyChart"] .js-plotly-plot')]
                            .filter(e => e.getBoundingClientRect().height > 0);
                        return plots.length >= n && plots.slice(0,n).every(e => e._fullLayout && e._fullData?.length);
                    }''',arg=expected_plots,timeout=30000)
                    page.evaluate('async () => { await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame); }')
                exceptions=page.get_by_test_id('stException').all_text_contents()
                assert not exceptions,exceptions
                if i==6:
                    sms=page.get_by_text('R2 synthetic SMS',exact=True)
                    color=sms.evaluate('(e)=>getComputedStyle(e).color')
                    assert color==('rgb(8, 12, 13)' if light else 'rgb(232, 232, 229)'),color
                assert not page.get_by_role('button',name='Exécuter la simulation',exact=True).count()
                assert not page.get_by_role('button',name='Run simulation',exact=True).count()
                checks.append({'language':language,'theme':'light' if light else 'dark','step':i+1,'exceptions':exceptions})
                if (language=='FR' and not light) or (language=='EN' and light):
                    page.screenshot(path=str(OUT/'screenshots'/f'{language}_{i+1:02d}.png'),full_page=True)
                if i==7:
                    assert page.locator('audio').count()==3
                    for n in range(3):
                        audio=page.locator('audio').nth(n)
                        audio.evaluate('(a)=>a.play()');page.wait_for_timeout(300)
                        result=audio.evaluate('(a)=>({time:a.currentTime,paused:a.paused,error:a.error?.message})')
                        audio.evaluate('(a)=>a.pause()')
                        assert result['time']>0 and not result['error'],result
                        audio_checks.append({'language':language,'theme':'light' if light else 'dark','player':n,**result})
                if i<len(titles)-1:
                    page.get_by_role('button',name='Suivant' if language=='FR' else 'Next',exact=True).click()
            assert page.get_by_role('button',name='Suivant' if language=='FR' else 'Next',exact=True).is_disabled()
            page.get_by_role('button',name='Précédent' if language=='FR' else 'Previous',exact=True).click()
            page.get_by_role('heading',name=titles[7][language=='EN'],exact=True).wait_for()
            side.get_by_text('Mode Expert' if language=='FR' else 'Expert mode',exact=True).click()
            page.get_by_role('heading',name='01 · '+('Vue générale' if language=='FR' else 'Overview'),exact=True).wait_for()
            assert side.get_by_role('radiogroup').nth(2).locator('label').count()==12
            color=side.evaluate('(e)=>getComputedStyle(e).backgroundColor')
            assert color==('rgb(232, 232, 229)' if light else 'rgb(30, 33, 36)'),color
            context.close()
    # Optional autoplay advances one page, pauses, and stops when leaving Discovery.
    context=browser.new_context(viewport={'width':1440,'height':1400});page=context.new_page();page.goto(URL)
    page.get_by_role('heading',name='Découverte',exact=True).wait_for(timeout=45000)
    page.get_by_role('combobox',name='Temps par étape',exact=True).click();page.get_by_role('option',name='8 s',exact=True).click()
    page.get_by_role('button',name='Lecture automatique',exact=True).click()
    page.get_by_role('heading',name='Voir le signal IQ',exact=True).wait_for(timeout=15000)
    page.get_by_role('button',name='Pause',exact=True).click();page.wait_for_timeout(9000)
    assert page.get_by_role('heading',name='Voir le signal IQ',exact=True).count()==1
    page.get_by_role('button',name='Lecture automatique',exact=True).click()
    page.get_by_test_id('stSidebar').get_by_text('Mode Expert',exact=True).click()
    page.get_by_role('heading',name='01 · Vue générale',exact=True).wait_for()
    page.wait_for_timeout(9000)
    page.get_by_test_id('stSidebar').get_by_text('Mode Expert',exact=True).click()
    page.get_by_role('heading',name='Voir le signal IQ',exact=True).wait_for()
    assert page.get_by_role('button',name='Lecture automatique',exact=True).count()==1
    context.close();browser.close()

result={'verdict':'PASS','navigation':checks,'audio':audio_checks,
        'autoplay_advance_pause_and_expert_stop':'PASS','page_errors':errors,'external_requests':external}
(OUT/'browser_discovery.json').write_text(json.dumps(result,indent=2)+'\n')
assert not errors and not external
print(json.dumps({'verdict':'PASS','navigation_checks':len(checks),'audio_checks':len(audio_checks),'autoplay':'PASS'}))
