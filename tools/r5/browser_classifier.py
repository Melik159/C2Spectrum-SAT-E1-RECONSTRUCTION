"""Verify bilingual labels against the frozen classifier, in actual Chromium."""
import json
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path(os.getenv('R5_BROWSER_OUTPUT', str(ROOT / '.private/r6/browser-verification')))
OUTPUT.mkdir(parents=True, exist_ok=True)
(OUTPUT / 'screenshots').mkdir(exist_ok=True)
bundled = ROOT / '.private/r6/browsers'
if bundled.exists():
    os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', str(bundled))
checks = []
with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, chromium_sandbox=True)
    page = browser.new_page(viewport={'width': 1600, 'height': 1100})
    page.goto(os.getenv('R5_GUI_URL', 'http://127.0.0.1:8501'))
    page.get_by_role('heading', name='01 · Vue générale', exact=True).wait_for(timeout=45000)
    for language, unknown in [('FR', 'Indéterminé'), ('EN', 'Unknown')]:
        if language == 'EN':
            page.get_by_test_id('stSidebar').get_by_role('combobox').first.click()
            page.get_by_role('option', name='EN', exact=True).click()
            time.sleep(1)
        page.get_by_test_id('stSidebar').get_by_role('radiogroup').nth(2).locator('label').nth(10).click()
        time.sleep(1)
        page.get_by_role('combobox', name='Étude' if language == 'FR' else 'Study', exact=True).click()
        page.get_by_role('option', name='8PSK', exact=True).click()
        page.wait_for_function("() => [...document.querySelectorAll('.js-plotly-plot')].some(p => p.data?.[0]?.type === 'heatmap')")
        labels = page.locator('.js-plotly-plot').first.evaluate('(p) => ({x: p.data[0].x, y: p.data[0].y})')
        expected = ['BPSK', 'QPSK', '8PSK', unknown]
        assert labels == {'x': expected, 'y': expected}, labels
        assert page.get_by_test_id('stException').count() == 0
        page.get_by_text('Sept échecs 8PSK conservés' if language == 'FR' else 'Seven retained 8PSK failures', exact=False).wait_for()
        time.sleep(1)
        page.screenshot(path=str(OUTPUT / 'screenshots' / (language + '_classifier_final.png')), full_page=True)
        checks.append({'language': language, 'displayed_labels': labels, 'frozen_trials': 40, 'retained_8psk_unknown_failures': 7})
    browser.close()
(OUTPUT / 'browser_classifier.json').write_text(json.dumps({'verdict': 'PASS', 'checks': checks}, indent=2))
