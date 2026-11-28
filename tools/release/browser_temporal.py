"""Real mouse/clock/audio qualification of the recorded temporal explorer."""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from sate1_gui.discovery import TITLES
from sate1_gui.theme import contrast as contrast_ratio


def main():
    p=argparse.ArgumentParser();p.add_argument('--url',default='http://127.0.0.1:8771')
    p.add_argument('--output',type=Path,required=True);p.add_argument('--headed-firefox',action='store_true')
    p.add_argument('--browsers',nargs='+',default=['chromium','firefox']);a=p.parse_args()
    assert urlsplit(a.url).hostname in ('127.0.0.1','localhost')
    a.output.mkdir(parents=True,exist_ok=True);report={'cases':[],'errors':[],'external':[],'versions':{}}
    audit=Path(__file__).with_name('contrast_audit.js').read_text()
    with sync_playwright() as pw:
        for browser_name in a.browsers:
            b=getattr(pw,browser_name).launch(headless=not(browser_name=='firefox' and a.headed_firefox),**({'chromium_sandbox':True} if browser_name=='chromium' else {}))
            report['versions'][browser_name]=b.version
            for language in ('FR','EN'):
                for light in (False,True):
                    started=time.monotonic()
                    T=lambda fr,en:fr if language=='FR' else en
                    ctx=b.new_context(viewport={'width':1536,'height':1200});page=ctx.new_page()
                    page.on('pageerror',lambda e:report['errors'].append(str(e)))
                    def route(r):
                        if urlsplit(r.request.url).hostname not in ('127.0.0.1','localhost'):
                            report['external'].append(r.request.url);r.abort()
                        else:r.continue_()
                    page.route('**/*',route);page.goto(a.url)
                    page.get_by_role('heading',name='Découverte',exact=True).wait_for(timeout=45000)
                    side=page.get_by_test_id('stSidebar')
                    def select(label,option):
                        page.get_by_role('combobox',name=label,exact=True).click()
                        page.get_by_role('option',name=option,exact=True).click()
                    if language=='EN':select('FR / EN','EN')
                    if light:side.get_by_text(T('Clair','Light'),exact=True).click()
                    # The Discovery link opens the same retained R3 corpus.
                    for step in range(5):
                        page.get_by_role('button',name=T('Suivant','Next'),exact=True).click()
                        page.get_by_role('heading',name=T(*TITLES[step+1]),exact=True).wait_for()
                    page.get_by_role('button',name=T('Explorer les voies dans le temps','Explore timeslots over time'),exact=True).click()
                    page.get_by_role('heading',name=T('Explorer les voies dans le temps','Explore timeslots over time'),exact=True).wait_for()
                    def ready(identifier=None,direction='ab'):
                        page.wait_for_function('''()=>{let p=document.querySelector('.js-plotly-plot');return p?._fullData?.length===3 && p.data[1].customdata?.length>0}''',timeout=30000)
                        page.wait_for_function('!document.querySelector(\'[data-stale="true"]\')',timeout=45000)
                        if identifier:
                            page.wait_for_function('(q)=>document.querySelector(".js-plotly-plot")?._fullLayout?.uirevision?.startsWith(q)',arg=identifier+'-'+direction+'-',timeout=30000)
                        assert not page.get_by_test_id('stException').count()
                    ready()
                    def click_cell(ts,at):
                        chart=page.locator('.js-plotly-plot').first;chart.scroll_into_view_if_needed()
                        ready()  # Plotly may initialize lazily only after scrolling into view.
                        point=chart.evaluate('''(p,q)=>{const i=p.data[1].customdata.reduce((best,v,i,all)=>v[0]===q.ts && Math.abs(v[1]-q.at)<Math.abs(all[best][1]-q.at)+(all[best][0]===q.ts?0:1e9)?i:best,0); const v=p.data[1].customdata[i],l=p._fullLayout,b=p.getBoundingClientRect();return {x:b.x+l.xaxis._offset+l.xaxis.l2p(v[1]),y:b.y+l.yaxis._offset+l.yaxis.l2p(v[0]),time:v[1]}}''',{'ts':ts,'at':at})
                        page.mouse.click(point['x'],point['y'])
                        expect(page.get_by_text(re.compile('^'+T('Inspection : ','Inspecting: ')+f'TS{ts:02d}'))).to_be_visible(timeout=15000)
                        return point['time']
                    clicked=click_cell(16,.5)
                    expect(page.get_by_text('R2 synthetic SMS',exact=True)).to_be_visible()
                    # Timeline selection must genuinely change the shared slider.
                    slider=page.get_by_test_id('stSlider').get_by_role('slider')
                    # A nearby event diamond may intentionally win over its activity cell.
                    selected_time=float(slider.input_value())
                    assert abs(selected_time-clicked)<.1
                    clicked=selected_time
                    select(T('Vitesse','Speed'),'×0.25')
                    def position():
                        text=page.get_by_text(re.compile(r'^(Lecture|Playing|En pause|Paused|Arrêté|Stopped|Terminé|Ended) ·')).inner_text()
                        return float(text.split(' · ')[1].split(' / ')[0])
                    page.get_by_role('button',name=T('Lecture','Play'),exact=True).click()
                    expect(page.get_by_text(re.compile('^'+T('Lecture ·','Playing ·')))).to_be_visible()
                    page.wait_for_timeout(1400)
                    page.get_by_role('button',name='Pause',exact=True).click()
                    expect(page.get_by_text(re.compile('^'+T('En pause ·','Paused ·')))).to_be_visible()
                    paused=position();assert paused>clicked+.3,(clicked,paused)
                    page.wait_for_timeout(900);assert position()==paused,(paused,position())
                    page.get_by_role('button',name=T('Reprise','Resume'),exact=True).click()
                    expect(page.get_by_text(re.compile('^'+T('Lecture ·','Playing ·')))).to_be_visible()
                    page.wait_for_timeout(1400)
                    page.get_by_role('button',name='Pause',exact=True).click()
                    expect(page.get_by_text(re.compile('^'+T('En pause ·','Paused ·')))).to_be_visible()
                    assert position()>paused,(paused,position())
                    page.get_by_role('button',name=T('Arrêt','Stop'),exact=True).click()
                    expect(slider).to_have_value('0')
                    page.wait_for_timeout(2000)  # Stop recreates the non-refreshing fragment.
                    ready()
                    click_cell(0,.5)
                    expect(page.get_by_text(T('Contrôles CRC-4','CRC-4 checks'),exact=True)).to_be_visible()
                    click_cell(1,.5)
                    audio=page.locator('audio');expect(audio).to_have_count(1)
                    audio.evaluate('(a)=>a.play()');page.wait_for_timeout(250)
                    audio_result=audio.evaluate('(a)=>({time:a.currentTime,error:a.error?.message})');audio.evaluate('(a)=>a.pause()')
                    assert audio_result['time']>0 and not audio_result['error']
                    click_cell(20,1.5)
                    expect(page.get_by_text(re.compile('PPP/HDLC'))).to_be_visible()
                    click_cell(16,.5)
                    page.get_by_text(T('Octets, événements et provenance','Bytes, events and provenance'),exact=True).click()
                    with page.expect_download() as dl:page.get_by_role('button',name=T('Octets de la voie affichée','Displayed timeslot bytes'),exact=True).click()
                    download=dl.value;path=Path(download.path());assert 1<=path.stat().st_size<=64
                    contrast=page.evaluate(audit)
                    assert not contrast['failures'],contrast['failures'][:3]
                    overlays=page.locator('.js-plotly-plot').first.evaluate('(p)=>p._fullLayout.shapes.map(s=>s.line.color)')
                    assert all(contrast_ratio(c,'#080C0D')>=3 and contrast_ratio(c,'#D01F26')>=3 and contrast_ratio(c,'#858B8F')>=3 for c in overlays)
                    name=f'{browser_name}_{language}_{"light" if light else "dark"}'
                    page.locator('.js-plotly-plot').first.scroll_into_view_if_needed()
                    page.screenshot(path=str(a.output/(name+'.png')),full_page=True)
                    page.locator('.js-plotly-plot').nth(1).scroll_into_view_if_needed()
                    page.screenshot(path=str(a.output/(name+'_raster.png')),full_page=True)
                    page.get_by_text('R2 synthetic SMS',exact=True).scroll_into_view_if_needed()
                    page.screenshot(path=str(a.output/(name+'_services.png')),full_page=True)
                    select(T('Expérience historique','Historical experiment'),'VOIX / VOICE · 38 s')
                    ready('voice_38')
                    expect(page.get_by_text(re.compile(T('Corpus vocal distinct :','Separate voice corpus:')))).to_be_visible()
                    click_cell(16,1.)
                    assert not page.get_by_text('R2 synthetic SMS',exact=True).count()
                    # Switch direction and corpus without retaining the prior SMS rows.
                    page.get_by_text('BA',exact=True).click();ready('voice_38','ba')
                    select(T('Expérience historique','Historical experiment'),'R3 · 300 s');ready('r3_300','ba')
                    click_cell(31,2.)
                    expect(page.get_by_text(re.compile(T('Voie réservée','Reserved timeslot')))).to_be_visible()
                    assert not page.get_by_test_id('stException').count()
                    report['cases'].append({'browser':browser_name,'language':language,'theme':'light' if light else 'dark','click_time':clicked,'clock_pause_resume_stop':'PASS','speed':0.25,'wall_seconds':time.monotonic()-started,'audio':audio_result,'download_bytes':path.stat().st_size,'contrast_measurements':len(contrast['measurements']),'contrast_failures':len(contrast['failures']),'heatmap_overlay_colours':overlays,'screenshot':name+'.png','corpora':['r3_10','voice_38','r3_300']})
                    (a.output/'browser_temporal.json').write_text(json.dumps(report,indent=2)+'\n')
                    print(name,'PASS',flush=True);ctx.close()
            b.close()
    assert not report['errors'] and not report['external']
    report['verdict']='PASS';(a.output/'browser_temporal.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
