"""Editorial translations of preserved plots; no modem or campaign is run.

For R4 SVGs only text content and, where needed, text size change. A structural
comparison rejects any change to plotted geometry, embedded rasters or numbers
outside translated labels. Literal protocol dissections and SMS contents stay
unchanged. The voice view is drawn from the four retained decoded WAV files.
"""
from pathlib import Path
import copy, hashlib, json, re, subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'figures/r6_fr'
NS = '{http://www.w3.org/2000/svg}'
ET.register_namespace('', NS[1:-1])
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def geometry(root):
    tree = copy.deepcopy(root)
    for node in tree.iter(NS + 'text'):
        node.text = ''
        # The original font size is the only attribute editorial changes allow.
        node.set('style', re.sub(r'font-size:[^;]+;', '', node.get('style', '')))
    return ET.tostring(tree)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    labels = dict(line.split('\t', 1) for line in
                  Path(__file__).with_name('labels_fr.tsv').read_text().splitlines())
    records = []
    inventory = []
    for source in sorted((ROOT / 'figures/r4').glob('*.svg')):
        tree = ET.parse(source)
        before = geometry(tree.getroot())
        count = 0
        for node in tree.iter(NS + 'text'):
            text = node.text or ''
            if text in labels:
                translated = labels[text]
                node.text = translated
                # Fit long French labels inside their original display space.
                ratio = min(1., (len(text) + 8) / (len(translated) + 8))
                if ratio < 1:
                    node.set('style', re.sub(r'font-size: ([0-9.]+)px',
                        lambda m: f'font-size: {float(m[1]) * max(.76, ratio):.3f}px',
                        node.get('style', '')))
                count += 1
            inventory.append({'figure': source.stem, 'source': ''.join(node.itertext()).strip(),
                              'translated_label': text in labels})
        assert geometry(tree.getroot()) == before, source.name
        dest = OUT / source.name
        tree.write(dest, encoding='utf-8', xml_declaration=True)
        subprocess.run(['rsvg-convert', '-f', 'pdf', '-o', str(dest.with_suffix('.pdf')), str(dest)], check=True)
        records.append({'figure': source.stem, 'source': str(source.relative_to(ROOT)),
            'source_sha256': sha(source), 'svg': str(dest.relative_to(ROOT)),
            'svg_sha256': sha(dest), 'pdf_sha256': sha(dest.with_suffix('.pdf')),
            'translated_labels': count, 'data_geometry_unchanged': True,
            'method': 'SVG text-only translation; literal protocol excerpts retained'})
    records.append(voice())
    evidence = ROOT / 'evidence/r6_editorial'
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / 'figure_translations.json').write_text(json.dumps(records, indent=2, ensure_ascii=False))
    (evidence / 'figure_label_inventory.json').write_text(json.dumps(inventory, indent=2, ensure_ascii=False))
    print(json.dumps({'figures': len(records), 'r4_geometry_checks': len(records)-1}))

def voice():
    import numpy as np
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from scipy.io import wavfile
    from scipy.signal import spectrogram
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Inter','Noto Sans','DejaVu Sans'],
        'svg.fonttype': 'none', 'svg.hashsalt': 'SAT-E1-R6-EDITORIAL',
        'axes.spines.top': False, 'axes.spines.right': False})
    source = ROOT / 'artifacts/r3_voice_extension'
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex='col', sharey=True)
    data = {}; inputs = []; exact = {}
    for row, direction in enumerate(('ab', 'ba')):
        waveforms = []
        for col, (folder, suffix, label) in enumerate((('reference_wav', '_alaw_decoded', 'Référence A-law'),
                                                       ('reconstructed_wav', '', 'Reconstruction'))):
            path = source / folder / f'conversation_01_{direction}{suffix}.wav'
            rate, values = wavfile.read(path)
            assert rate == 8000 and values.ndim == 1 and values.dtype == np.int16
            waveforms.append(values)
            f, t, p = spectrogram(values.astype(float)/32768, fs=rate, window='hann',
                nperseg=256, noverlap=192, nfft=512, scaling='spectrum', mode='psd')
            db = 10 * np.log10(np.maximum(p, 1e-12))
            axes[row,col].pcolormesh(t, f, db, shading='auto', cmap='gray_r', vmin=-100, vmax=-25, rasterized=True)
            axes[row,col].set(ylim=(0,4000), title=f'{direction.upper()} — {label}')
            for freq in (300, 3400): axes[row,col].axhline(freq, color='#D01F26', linewidth=.7)
            data[f'{direction}_{"reference" if col==0 else "reconstructed"}'] = db.astype(np.float32)
            data[f'{direction}_frequency_hz'] = f.astype(np.float32)
            data[f'{direction}_time_seconds'] = t.astype(np.float32)
            inputs.append({'path': str(path.relative_to(ROOT)), 'sha256': sha(path)})
        exact[direction] = bool(np.array_equal(*waveforms))
        axes[row,0].set_ylabel('Fréquence (Hz)')
    for axis in axes[1]: axis.set_xlabel('Temps (s)')
    fig.suptitle('Conversation 01 — spectrogrammes comparés en bande téléphonique')
    fig.tight_layout()
    for suffix in ('svg','pdf','png'):
        path = OUT / f'spectrogram_conversation_01.{suffix}'
        metadata = {'Date': None} if suffix=='svg' else {'CreationDate': None, 'ModDate': None} if suffix=='pdf' else {}
        fig.savefig(path, metadata=metadata, dpi=200)
    plt.close(fig)
    path = OUT / 'spectrogram_conversation_01.npz'
    np.savez_compressed(path, **data)
    return {'figure': 'spectrogram_conversation_01', 'inputs': inputs,
        'method': 'Retained decoded WAVs; same Hann/256/192/512 spectrum convention as original voice view',
        'sha256': {p.suffix: sha(p) for p in OUT.glob('spectrogram_conversation_01.*')},
        'decoded_wav_equal': exact, 'new_modem_execution': False}

if __name__ == '__main__':
    main()
