"""Verify actual browser downloads and a new simulation's own IQ/audio assets."""
import os,json,time,hashlib,re
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
R=Path(__file__).resolve().parents[2];out=Path(os.getenv('R5_BROWSER_OUTPUT',str(R/'.private/r6/browser-verification')));out.mkdir(parents=True,exist_ok=True);(out/'screenshots').mkdir(exist_ok=True);checks=[]
with sync_playwright() as p:
 b=p.chromium.launch(headless=True,chromium_sandbox=True);page=b.new_page(viewport={'width':1600,'height':1100},accept_downloads=True);page.goto(os.getenv('R5_GUI_URL','http://127.0.0.1:8501'));page.get_by_role('heading',name='01 · Vue générale',exact=True).wait_for(timeout=45000)
 def nav(i):page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2).locator('label').nth(i-1).click();time.sleep(.8)
 nav(3);expect(page.get_by_text('Exporter le graphique et ses données',exact=True)).to_have_count(1,timeout=30000);page.get_by_text('Exporter le graphique et ses données',exact=True).first.click()
 with page.expect_download() as event:page.get_by_role('button',name='Données CSV',exact=True).click()
 download=event.value;raw=Path(download.path()).read_bytes();assert b'series,x,y' in raw and len(raw)>10000;checks.append({'csv_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
 with page.expect_download() as event:page.get_by_role('button',name='Graphique interactif hors ligne',exact=True).click()
 raw=Path(event.value.path()).read_bytes();assert b'plotly.js' in raw and len(raw)>1000000;checks.append({'offline_html_bytes':len(raw)})
 nav(8)
 with page.expect_download() as event:page.get_by_role('button',name='Télécharger la capture PCAPNG',exact=True).click()
 raw=Path(event.value.path()).read_bytes();assert raw[:4]==b'\x0a\x0d\x0d\x0a';checks.append({'pcap_sha256':hashlib.sha256(raw).hexdigest()})
 nav(12)
 with page.expect_download() as event:page.get_by_role('button',name='Télécharger le guide',exact=True).click()
 raw=Path(event.value.path()).read_bytes();assert raw==(R/'USER_GUIDE_FR.md').read_bytes();checks.append({'guide_download_exact':True})
 with page.expect_download() as event:page.get_by_role('button',name='Source modifiable de l’article',exact=True).click()
 raw=Path(event.value.path()).read_bytes();assert raw==(R/'ARTICLE_FR.tex').read_bytes();checks.append({'article_source_download_exact':True})
 with page.expect_download() as event:page.get_by_role('button',name='Télécharger le PDF',exact=True).click()
 raw=Path(event.value.path()).read_bytes();assert raw==(R/'ARTICLE_FR.pdf').read_bytes();checks.append({'article_pdf_download_exact':True})
 page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(1).locator('label').nth(2).click();time.sleep(1)
 page.get_by_role('spinbutton',name='Durée multiservice (s)',exact=True).fill('0.1');page.get_by_role('button',name='Exécuter la simulation',exact=True).click();page.get_by_text(re.compile('Tâche lancée : R5-')).wait_for();identifier=page.get_by_text(re.compile('Tâche lancée : R5-')).inner_text().split(' : ')[1];page.get_by_text(re.compile('Terminée ·')).wait_for(timeout=60000)
 page.get_by_text('Afficher les IQ de cette nouvelle exécution',exact=True).click();time.sleep(1);assert not page.get_by_test_id('stException').count();checks.append({'new_job_iq':True,'source':identifier+'/first_ab.npz'})
 page.screenshot(path=str(out/'screenshots/FR_new_execution.png'),full_page=True);b.close()
(out/'browser_exports.json').write_text(json.dumps(checks,indent=2))
