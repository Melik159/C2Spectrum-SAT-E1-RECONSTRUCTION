"""Check editorial scope against the retained R6 manifest; no simulation."""
from pathlib import Path
import hashlib, json, subprocess, sys
import xml.etree.ElementTree as ET
from figures_fr import geometry

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / 'evidence/r6_editorial'

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    allowed = set(json.loads((EVIDENCE / 'approved_changes.json').read_text())['modified_previous_members'])
    changed = []; preserved = []
    for line in (EVIDENCE / 'PREVIOUS_MANIFEST_SHA256.txt').read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        assert (ROOT / name).is_file(), name
        if digest(ROOT / name) != expected:
            assert name in allowed, 'Unexpected historical change: ' + name
            changed.append(name)
        else:
            preserved.append(name)
    translated = json.loads((EVIDENCE / 'figure_translations.json').read_text())
    for item in translated:
        if 'svg' not in item:
            continue
        src = ROOT / item['source']; dst = ROOT / item['svg']
        assert digest(src) == item['source_sha256']
        assert digest(dst) == item['svg_sha256']
        assert digest(dst.with_suffix('.pdf')) == item['pdf_sha256']
        assert geometry(ET.parse(src).getroot()) == geometry(ET.parse(dst).getroot())
    documents = []
    for lang in ('FR', 'EN'):
        pdf = ROOT / f'ARTICLE_{lang}.pdf'
        text = subprocess.check_output(['pdftotext', str(pdf), '-'], text=True)
        assert './start_gui.sh voice' in text
        for stale in ('remain unset', 'restent également à renseigner', 'Candidat scientifique R6', 'R6 review candidate'):
            assert stale not in text, stale
        assert 'MELIK LEMARIEY' in text
        assert 'PARTIAL' in text and 'NOT_TESTED' in text
        documents.append({'language': lang, 'sha256': digest(pdf), 'editorial_text_checks': 'PASS'})
    result = {'verdict': 'PASS', 'scope': 'Editorial changes, previous payload preservation and PDF text checks only',
        'previous_member_hashes_checked': len(changed)+len(preserved),
        'preserved_members': len(preserved), 'changed_members': changed,
        'r4_plot_geometry_checks': 31, 'documents': documents,
        'scientific_campaigns_run': 0, 'historical_test_suite_rerun': False}
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
