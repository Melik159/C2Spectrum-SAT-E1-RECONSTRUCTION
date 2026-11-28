# SAT-E1 interactive laboratory — R6

C2Spectrum distribution candidate document · 27 November 2026 · scientific reference `9b68a9e`.

## 1. Installation

See [Linux](INSTALL_LINUX.md) and [Windows WSL2 — NOT_TESTED](INSTALL_WINDOWS.md). After setup, run `./start_gui.sh`. No long simulation starts automatically.

## 2. Select a mode and corpus

The FR/EN language selector and dark/light appearance remain accessible in the sidebar. The experiment selector distinguishes the historical 1-second reference, R3 campaigns lasting 10, 60 and 300 seconds, the 38-second voice corpus, 576 Monte-Carlo trials and 90 ablation trials.

**Results Explorer** loads existing evidence and views without rerunning campaigns. Charts may compute display transformations of retained data. **Recorded Replay** follows the chronology of already reconstructed events. Play, pause, resume, stop, beginning, seek and speed controls do not rerun the modem. Audio uses separate players; their clocks are not synchronized to the global event cursor.

**Simulation** starts the engine in a separate process. Configuration exposes Es/N0, AWGN activation, frequency offset, sample delay, IQ imbalance, DC offset, duration and seed. Every new configuration is experimental. The seed controls the channel, not cryptographic randomness in new TLS sessions; their bytes differ between generations. Pause, resume and stop take effect at the next burst boundary; the interface remains navigable. At most two jobs are allowed. An interrupted job never receives PASS.

Standalone voice execution is also available:

```bash
./start_gui.sh voice
```

This scenario retains six segments of 160/160/160/160/160/11 bursts per direction. Acquisition restarts between segments; this is not continuous 38-second acquisition. No Git checkpoint transition is needed. Each job is stored in `.private/r6/state/jobs/`, with configuration, version, logs, results and manifest. TLS generation secrets remain outside interface exports.

## 3. Explore the twelve sections

| Section | Content and scope |
|---|---|
| Overview | Bits, errors, erasures, CRC, services, time, memory and experiment verdict; separate overall PARTIAL qualification. |
| Satellite | Eutelsat 10B GEO reference; geometry and link-budget assumptions. No real link. |
| IQ Signal | Retained R4 diagnostic window, I/Q, envelope, FFT, Welch, waterfall, constellations, eye and synchronization. |
| Channel Coding | Recorded stage lengths, FEC parameters and explicitly separate RS correction maps. |
| Binary Stream | Rasters, 256/259 periods, FAS/NFAS/CRC-4, entropy and reliability. A raster alone cannot identify a protocol. |
| E1 Multiplexer | Activity of 32 timeslots, channel selection and reconstructed-window export. |
| Voice | Eight synthetic dialogues, eight languages, AB/BA/stereo, A-law reference, reconstruction and spectrograms. |
| SS7 Signaling | MTP2/MTP3, ISUP, SCCP/TCAP/MAP and CIC–TS events from reconstructed multiplexes. |
| Short Messages | Separate counts of TPDU segments, transactions and complete reassembled messages. |
| Internet Services | PPP/IP captures, TCP sequences, HTTP file and encrypted TLS transport. |
| Scientific Results | BER/SER/EVM, intervals, ablation, confusion, interleaving and cross-layer results. |
| Documentation | Updated FR/EN R6 articles, user guides and qualification documents. |

Charts support zoom, expanded viewing and SVG export through their toolbar. The export panel provides CSV data actually displayed and a standalone interactive HTML page. Axes and hover labels follow the selected language. Native TShark output and JSON receipt keys remain unmodified technical sources.

PCAPNG captures can be downloaded or opened in Wireshark on the local server desktop when available. The interface does not listen to a network interface or capture real traffic.

## 4. Interpret the evidence correctly

The R4 IQ diagnostic belongs exclusively to the first AB burst of the R3 10-second campaign: 46.875 ms at 8 Msamples/s. It is explicitly presented as a reference when a different experiment is selected. Full IQ recordings of long campaigns are not invented. Clean data and error maps requiring ground truth are identified.

Voice has its own corpus; it does not replace R3 signaling captures. Audio sources were synthesized by eSpeak NG, without recordings of people. Stereo places AB on the left and BA on the right. A-law equality is not a perceptual quality measurement.

Symbol-domain Monte-Carlo and ablation studies do not traverse the complete IQ synchronization chain. The observed 6 dB threshold means 0 failures in 96 trials, with an exact 95% upper bound of 3.77%; it does not demonstrate a risk below 1%. The seven original 8PSK failures are retained. Profile B remains experimental; no DVB-S certification or hardware RF qualification is claimed.

Zero observed errors do not imply theoretical zero BER. Following an erasure, new simulation exports follow surviving bytes: their chronology no longer matches the original stream. Source data never replace losses. TLS means identification and integrity of encrypted transport, without decryption or secret access.

## 5. Verification and rights

`./start_gui.sh test` runs the 76 historical tests and additional tests. A portable isolation adapter replaces the old `.venv` path dependency; no historical test is intentionally excluded. See the R6 matrix for actual outcomes. `verify` checks public manifests and retained numerical evidence. Private sources, results and historical manifests are unchanged. Anonymized metadata are explicitly identified derivatives.

[License review / Revue des licences](R6_LICENSE_REVIEW.md). Inter / Noto Sans / Arial; IBM Plex Mono / DejaVu Sans Mono.
