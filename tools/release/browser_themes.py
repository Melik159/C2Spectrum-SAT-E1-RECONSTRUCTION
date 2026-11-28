"""Real Chromium/Firefox route and component contrast qualification.

Launch the application and theme_components.py on separate localhost ports.
The browser dependencies are the existing locked Playwright version. Sandboxes
stay enabled. No simulation action is submitted, no experiment is modified.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from PIL import Image

from sate1_gui.discovery import TITLES
from sate1_gui.app import SECTIONS

ROOT=Path(__file__).resolve().parents[2]
AUDIT=(Path(__file__).with_name('contrast_audit.js')).read_text()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:8506')
    parser.add_argument('--components-url',default='http://127.0.0.1:8507')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--browsers',nargs='+',default=['chromium','firefox'])
    parser.add_argument('--languages',nargs='+',choices=['FR','EN'],default=['FR','EN'])
    parser.add_argument('--themes',nargs='+',choices=['dark','light'],default=['dark','light'])
    parser.add_argument('--components-only',action='store_true')
    parser.add_argument('--only-discovery-step',type=int,choices=range(1,10),help='Targeted recheck; the report records its reduced scope')
    parser.add_argument('--headed-firefox',action='store_true',help='Use an isolated display for Firefox WebGL when headless graphics is unavailable')
    args=parser.parse_args()
    for url in (args.url,args.components_url):
        assert urlsplit(url).hostname in ('localhost','127.0.0.1')
    out=args.output;out.mkdir(parents=True,exist_ok=True);(out/'screenshots').mkdir(exist_ok=True)
    jobs_before=set((ROOT/'.private').glob('*/jobs/*/config.json'))
    report={'browsers':{},'routes':[],'states':[],'page_errors':[],'external_requests':[],
            'requested_matrix':{'browsers':args.browsers,'languages':args.languages,'themes':args.themes,'components_only':args.components_only,'only_discovery_step':args.only_discovery_step},
            'scope':'Rendered UI text and Plotly text; frozen PDF/image text and native browser chrome excluded',
            'wcag_sources':['https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html',
                            'https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html']}
    def save():
        (out/'browser_matrix.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    def settled(page):
        page.wait_for_timeout(600)
        # A heading can arrive before the prior page's faded elements disappear.
        # Measure the finished view, not Streamlit's obsolete transition content.
        page.wait_for_function('!document.querySelector(\'[data-stale="true"]\')',timeout=45000)
        assert not page.get_by_test_id('stException').count(),page.get_by_test_id('stException').all_text_contents()
        assert not page.get_by_text('WebGL is not supported',exact=False).count(),'A chart failed to render WebGL'
        page.wait_for_function('''() => [...document.querySelectorAll('[data-testid="stPlotlyChart"]')]
          .every(e => {const p=e.querySelector('.js-plotly-plot');return p?._fullLayout && p?._fullData;})''',timeout=45000)
        page.evaluate('async()=>{await document.fonts.ready;await new Promise(requestAnimationFrame);}')
    def measure(page,meta,state,route=False,screenshot=False):
        settled(page)
        if route:
            expected_plots=([0,1,2,1,2,1,0,0,0] if meta['view'].startswith('discovery') else [1,2,1,1,2,2,1,1,0,0,1,0])[int(meta['view'][-2:])-1]
            # Streamlit may still show a lazy chart skeleton with no Plotly DOM.
            # An empty .every() check is not proof that the required chart loaded.
            page.wait_for_function('''n => [...document.querySelectorAll('.js-plotly-plot')]
                .filter(e=>e.getBoundingClientRect().width>0 && e.getBoundingClientRect().height>0
                  && getComputedStyle(e).visibility==='visible' && e._fullLayout && e._fullData).length===n''',arg=expected_plots,timeout=45000)
            settled(page)
        value=page.evaluate(AUDIT);value.update(meta,state=state)
        if screenshot:
            name='_'.join(str(meta[k]) for k in ('browser','language','theme','view'))+'_'+state+'.png'
            page.screenshot(path=str(out/'screenshots'/name),full_page=True)
            value['screenshot']='screenshots/'+name
            value['screenshot_sha256']=hashlib.sha256((out/value['screenshot']).read_bytes()).hexdigest()
            pixels=Image.open(out/value['screenshot']).convert('RGB')
            value['pixel_failures']=[]
            for sample in value['surfaces']:
                x,y=[round(sample[k]*value['device_pixel_ratio']) for k in ('x','y')]
                sample['actual']=list(pixels.getpixel((x,y)))
                sample['max_channel_error']=max(abs(a-b) for a,b in zip(sample['actual'],sample['expected']))
                if sample['max_channel_error']>2:value['pixel_failures'].append(sample)
        if route:
            value['plots']=[]
            for index,chart in enumerate(page.locator('.js-plotly-plot:visible').all()):
                chart.scroll_into_view_if_needed()
                page.wait_for_timeout(150)
                name='_'.join(str(meta[k]) for k in ('browser','language','theme','view'))+f'_plot{index+1:02d}.png'
                chart.screenshot(path=str(out/'screenshots'/name))
                styles=chart.evaluate('''e=>{const l=e._fullLayout;return {
                    background:l.paper_bgcolor,foreground:l.font.color,
                    hover_background:l.hoverlabel.bgcolor,hover_foreground:l.hoverlabel.font.color,
                    scene:l.scene?{background:l.scene.bgcolor,
                      axes:['xaxis','yaxis','zaxis'].map(k=>({background:l.scene[k].backgroundcolor,
                          foreground:l.scene[k].tickfont.color,title_color:l.scene[k].title.font.color}))}:null,
                    trace_types:e._fullData.map(t=>t.type)};}''')
                from sate1_gui.theme import contrast
                assert contrast(styles['foreground'],styles['background'])>=4.5
                assert contrast(styles['hover_foreground'],styles['hover_background'])>=4.5
                if styles['scene']:
                    for axis in styles['scene']['axes']:
                        assert contrast(axis['foreground'],axis['background'])>=4.5
                        assert contrast(axis['title_color'],axis['background'])>=4.5
                styles['screenshot']='screenshots/'+name
                styles['screenshot_sha256']=hashlib.sha256((out/styles['screenshot']).read_bytes()).hexdigest()
                value['plots'].append(styles)
        report['routes' if route else 'states'].append(value);save()
        if value['failures']:print('CONTRAST',meta,state,[(v['component'],v['example'][:45],round(v['ratio'],3)) for v in value['failures']],flush=True)
        if value.get('pixel_failures'):print('PIXEL',meta,state,value['pixel_failures'],flush=True)
        return value
    def choose(page,language,light,sidebar=True):
        scope=page.get_by_test_id('stSidebar') if sidebar else page
        if language=='EN':
            scope.get_by_role('combobox').first.click();page.get_by_role('option',name='EN',exact=True).click()
            page.wait_for_timeout(400)
        if light:scope.get_by_text('Clair' if language=='FR' else 'Light',exact=True).click()
        settled(page)
    def top(page):
        page.mouse.move(0,0)
        page.get_by_test_id('stMain').evaluate('(e)=>e.scrollTop=0')
        if page.get_by_test_id('stSidebar').count():
            page.get_by_test_id('stSidebar').evaluate('(e)=>e.scrollTop=0')
    with sync_playwright() as pw:
        for name in args.browsers:
            browser=getattr(pw,name).launch(headless=not(name=='firefox' and args.headed_firefox),**({'chromium_sandbox':True} if name=='chromium' else {}))
            report['browsers'][name]=browser.version
            report.setdefault('rendering',{})[name]='isolated display' if name=='firefox' and args.headed_firefox else 'headless'
            for language in args.languages:
                for selected_theme in args.themes:
                    light=selected_theme=='light'
                    meta={'browser':name,'language':language,'theme':'light' if light else 'dark','view':''}
                    print('RUN',name,language,meta['theme'],flush=True)
                    context=browser.new_context(viewport={'width':1440,'height':1100},locale='fr-FR' if language=='FR' else 'en-US',reduced_motion='reduce')
                    page=context.new_page();page.on('pageerror',lambda e:report['page_errors'].append(str(e)))
                    def route(request):
                        if urlsplit(request.request.url).hostname in ('localhost','127.0.0.1'):
                            request.continue_()
                        else:
                            report['external_requests'].append(request.request.url);request.abort()
                    page.route('**/*',route)
                    if not args.components_only:
                        page.goto(args.url);page.get_by_role('heading',name='Découverte',exact=True).wait_for(timeout=45000)
                        choose(page,language,light)
                        for i,title in enumerate(TITLES):
                            meta['view']=f'discovery_{i+1:02d}'
                            page.get_by_role('heading',name=title[language=='EN'],exact=True).wait_for(timeout=45000)
                            if args.only_discovery_step and i+1!=args.only_discovery_step:
                                page.get_by_role('button',name='Suivant' if language=='FR' else 'Next',exact=True).click()
                                continue
                            top(page);measure(page,meta.copy(),'normal',True,True)
                            while page.locator('details:not([open])>summary').count():
                                page.locator('details:not([open])>summary').first.click()
                            if page.locator('details').count():measure(page,meta.copy(),'expanded',screenshot=i in (1,3))
                            if i==0:
                                assert page.get_by_role('button',name='Précédent' if language=='FR' else 'Previous',exact=True).is_disabled()
                            if args.only_discovery_step:break
                            if i<8:page.get_by_role('button',name='Suivant' if language=='FR' else 'Next',exact=True).click()
                        if args.only_discovery_step:
                            context.close()
                            continue
                        page.get_by_test_id('stSidebar').get_by_text('Mode Expert' if language=='FR' else 'Expert mode',exact=True).click()
                        for i,title in enumerate(SECTIONS):
                            meta['view']=f'expert_{i+1:02d}'
                            page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2).locator('label').nth(i).click()
                            page.get_by_role('heading',name=f'{i+1:02d} · '+title[language=='EN'],exact=True).wait_for(timeout=45000)
                            top(page);measure(page,meta.copy(),'normal',True,True)
                            while page.locator('details:not([open])>summary').count():
                                page.locator('details:not([open])>summary').first.click()
                            if page.locator('details').count():measure(page,meta.copy(),'expanded',screenshot=i in (0,2))
                        # Input controls in the real Simulation screen; never submit.
                        page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(1).locator('label').nth(2).click()
                        page.get_by_role('button',name='Exécuter la simulation' if language=='FR' else 'Run simulation',exact=True).wait_for()
                        meta['view']='simulation_controls';top(page);measure(page,meta.copy(),'normal',screenshot=True)
                        assert set((ROOT/'.private').glob('*/jobs/*/config.json')) == jobs_before
                    # State coverage in an explicit UI-only fixture.
                    page.goto(args.components_url);page.get_by_role('heading',name='Contrôle des composants',exact=True).wait_for(timeout=45000)
                    choose(page,language,light,sidebar=False);meta['view']='components'
                    top(page);measure(page,meta.copy(),'normal',screenshot=True)
                    selector=page.get_by_role('combobox',name='Sélecteur' if language=='FR' else 'Selector',exact=True)
                    selector.click();page.get_by_role('option',name='Alpha',exact=True).wait_for()
                    measure(page,meta.copy(),'menu_selected',screenshot=True)
                    page.get_by_role('option',name='Beta',exact=True).hover();measure(page,meta.copy(),'menu_hover',screenshot=True)
                    page.get_by_role('option',name='Beta',exact=True).click()
                    field=page.get_by_role('textbox',name='Champ texte' if language=='FR' else 'Text field',exact=True)
                    field.fill('C2Spectrum');field.focus();measure(page,meta.copy(),'input_focus',screenshot=True)
                    button=page.get_by_role('button',name='Bouton principal' if language=='FR' else 'Primary button',exact=True)
                    button.hover();measure(page,meta.copy(),'button_hover',screenshot=True)
                    button.focus();measure(page,meta.copy(),'button_focus',screenshot=True)
                    button.hover();page.mouse.down();measure(page,meta.copy(),'button_active',screenshot=True);page.mouse.up()
                    page.get_by_test_id('stTooltipIcon').first.hover();page.wait_for_timeout(800)
                    assert page.get_by_role('tooltip').count() or page.get_by_test_id('stTooltipContent').count()
                    measure(page,meta.copy(),'tooltip',screenshot=True);page.mouse.move(0,0)
                    # Sort and filter the accessible table, retaining all original rows.
                    table=page.locator('.c2-table-panel').first
                    table.locator('th button').nth(1).click();assert table.locator('tbody tr').first.locator('td').nth(1).inner_text()=='1'
                    table.locator('input').fill('Alpha');assert table.locator('tbody tr:visible').count()==1
                    measure(page,meta.copy(),'table_filter',screenshot=True)
                    table.locator('input').fill('');table.locator('tbody tr').first.hover();measure(page,meta.copy(),'table_hover',screenshot=True)
                    table.locator('[data-c2-fullscreen]').click();page.wait_for_function('!!document.fullscreenElement')
                    measure(page,meta.copy(),'table_fullscreen',screenshot=True)
                    table.locator('[data-c2-fullscreen]').click();page.wait_for_function('!document.fullscreenElement')
                    # Actual Plotly point hover, using its data-to-screen transform.
                    chart=page.locator('.js-plotly-plot').first;chart.scroll_into_view_if_needed()
                    point=chart.evaluate('''e=>{const l=e._fullLayout,r=e.getBoundingClientRect();return {x:r.x+l.xaxis._offset+l.xaxis.d2p(1),y:r.y+l.yaxis._offset+l.yaxis.d2p(1)};}''')
                    page.mouse.move(point['x'],point['y']);page.wait_for_timeout(500)
                    assert page.locator('.hovertext').count(),'Expected a real Plotly hover label'
                    measure(page,meta.copy(),'plotly_hover',screenshot=True)
                    context.close()
            browser.close()
    values=report['routes']+report['states']
    report['verdict']='PASS' if values and not any(v['failures'] or v['unresolved'] or v.get('pixel_failures') for v in values) and not report['page_errors'] and not report['external_requests'] else 'FAIL'
    report['route_count']=len(report['routes']);report['state_count']=len(report['states'])
    expected=0 if args.components_only else (1 if args.only_discovery_step else 21)*len(args.browsers)*len(args.languages)*len(args.themes)
    if report['route_count']!=expected:report['verdict']='FAIL'
    report['minimum_text_ratio']=min(r['ratio'] for v in values for r in v['measurements'])
    save();print(json.dumps({k:report[k] for k in ['verdict','route_count','state_count','minimum_text_ratio']}),flush=True)
    return report['verdict']!='PASS'


if __name__=='__main__':raise SystemExit(main())
