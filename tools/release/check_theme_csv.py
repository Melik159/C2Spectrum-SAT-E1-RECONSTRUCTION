"""Verify that table filtering/sorting does not alter the exported CSV."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:8507')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    assert urlsplit(args.url).hostname in ('localhost','127.0.0.1')
    results=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(chromium_sandbox=True)
        for language in ('FR','EN'):
            for light in (False,True):
                page=browser.new_page(accept_downloads=True)
                page.goto(args.url)
                page.get_by_role('heading',name='Contrôle des composants').wait_for()
                if language=='EN':
                    page.get_by_role('combobox').first.click()
                    page.get_by_role('option',name='EN',exact=True).click()
                if light:page.get_by_text('Clair' if language=='FR' else 'Light',exact=True).click()
                table=page.locator('.c2-table-panel')
                table.locator('th button').nth(1).click()
                table.locator('input').fill('Alpha')
                assert table.locator('tbody tr:visible').count()==1
                with page.expect_download() as event:
                    page.get_by_role('button',name='Exporter le tableau CSV' if language=='FR' else 'Export table CSV').click()
                content=Path(event.value.path()).read_bytes()
                expected=(('Exemple,Valeur' if language=='FR' else 'Example,Value')+'\nAlpha,2\nBeta,1\n').encode()
                assert content==expected
                results.append({'language':language,'theme':'light' if light else 'dark','visible_rows':1,'exported_rows':2,'original_order_preserved':True,'sha256':hashlib.sha256(content).hexdigest(),'verdict':'PASS'})
                page.close()
        browser.close()
    args.output.write_text(json.dumps({'verdict':'PASS','cases':results},indent=2)+'\n')


if __name__=='__main__':main()
