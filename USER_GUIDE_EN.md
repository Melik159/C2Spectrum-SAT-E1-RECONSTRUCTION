# C2Spectrum SAT-E1 — User Guide

**Commands and procedures · English · 28 November 2026**\
C2Spectrum · R6 distribution · Scientific reference `9b68a9e`.

This local laboratory follows an **entirely synthetic** satellite signal through to reconstructed calls, SMS and files. Recorded results are available immediately after installation. No satellite, real telephone network or radio equipment is used. Overall scientific qualification remains **PARTIAL**.

## 1. Getting started after installation

In the Ubuntu file manager, open the extracted folder containing **start_gui.sh**, then choose **Open in Terminal**. A ZIP may contain a second folder: enter the one containing the launcher.

If “Local setup complete” has already appeared, do not install again. Run these commands in order:

```bash
./start_gui.sh doctor
./start_gui.sh
```

Open <http://localhost:8501> in Firefox or Chromium if the browser does not open automatically. Keep the terminal open. The server runs in the foreground: not getting a new prompt is normal. Opening the interface starts no long computation.

Select **EN** in the sidebar. **Discovery** provides nine guided steps. To listen immediately to reconstructed conversations, go to step 8 or enable **Expert mode → Results Explorer → 07 · Voice**. Use the audio player controls; there is no need to run `voice`.

**Already ran `./start_gui.sh voice`?** An identifier starting with `R5-`, followed by the shell prompt, means a background job has been launched. This command opens neither an audio player nor a browser. Open the interface, then **Expert mode → Simulation → Local job** and select that identifier. Do not run `voice` again to monitor progress. The R6 job manager retains the `R5-` prefix.

## 2. Installing and checking Linux

Ubuntu 22.04 x86-64 is the reference platform. Python **3.14.4** and locked dependencies are installed inside the project, without replacing system Python. Allow about 3 GB of free space, plus additional simulation storage. See [INSTALL_LINUX.md](INSTALL_LINUX.md) for system prerequisites.

If these prerequisites are missing, the following commands install system packages. Run them only if you choose this installation; the launcher never runs sudo itself. TShark does not need privileged capture permissions to read synthetic files.

```bash
sudo apt-get update
sudo apt-get install python3 ca-certificates bubblewrap tshark \
  ffmpeg cmake build-essential pkg-config
```

From a GitHub ZIP or source copy without bundled dependencies, with Internet access:

```bash
./start_gui.sh setup
./start_gui.sh doctor
./start_gui.sh verify
./start_gui.sh
```

From a standalone archive **containing all dependencies**, offline installation is available:

```bash
./start_gui.sh setup --offline
```

This variant cannot download files missing from a source ZIP. Once installed, recorded-results consultation works offline. SHA-256 hashes are checked; eSpeak NG is built locally without regenerating historical conversations.

Paths may contain spaces, parentheses and accented characters. With `cd`, quote the whole path. Adapt this example to your folder:

```bash
cd -- "$HOME/Downloads/C2Spectrum (1)"
```

If the ZIP has lost the launcher's executable permission:

```bash
chmod u+x start_gui.sh
```

After an interrupted installation, rerun `./start_gui.sh setup` in **the same folder**, then `doctor`. Do not delete results to attempt a repair. Never bypass a SHA-256 failure.

## 3. All Linux commands

Run these commands in the folder containing **start_gui.sh**. Simulation commands create work; consultation commands do not.

| Complete command | Effect |
|---|---|
| `./start_gui.sh setup` | Installs local dependencies; needs Internet if archives are missing. |
| `./start_gui.sh setup --offline` | Installs only from bundled dependencies. |
| `./start_gui.sh doctor` | Checks the environment and receiver isolation. |
| `./start_gui.sh verify` | Checks distribution hashes and scientific evidence. |
| `./start_gui.sh test` | Runs historical and additional tests without opening the interface. |
| `./start_gui.sh` | Starts the foreground server on port 8501. |
| `./start_gui.sh start` | Identical to the preceding command. |
| `./start_gui.sh start --no-browser` | Starts without requesting browser launch. |
| `./start_gui.sh start --port 8502` | Uses <http://localhost:8502> if another port is needed. |
| `./start_gui.sh background` | Starts the background server, prints its URL and returns the prompt. |
| `./start_gui.sh background --port 8502` | Background variant on another local port. |
| `./start_gui.sh stop` | Stops the server managed by background in this copy and requests its jobs to stop. |
| `./start_gui.sh voice` | Creates a new voice execution of 38 synthetic seconds and prints its identifier. |
| `./start_gui.sh simulate --seconds 1` | Creates a new multiservice simulation of one synthetic second. |

The `simulate` duration ranges from **0.05 to 300 s**; use a decimal point in the terminal, for example `--seconds 0.05`. The default is 1 s. `voice` fixes the duration at 38 s: this is not an estimate of computation time. Other channel parameters are configured in the interface.

To display help:

```bash
./start_gui.sh start --help
./start_gui.sh setup --help
./start_gui.sh background --help
```

**Stopping correctly.** First use the interface to stop jobs you no longer want running. For a server launched with `./start_gui.sh`, press **Ctrl+C** in its terminal. `stop` applies to the server launched by `background`, not the foreground server. Closing the browser tab stops neither server nor computations. Simulations are separate processes: Ctrl+C in the server terminal does not stop them.

## 4. Discovery: a tour without new computation

The sidebar retains **FR / EN**, **Dark / Light** and the **Expert mode** toggle. Turn the toggle off to return to Discovery.

Use **Next**, **Previous**, or **Autoplay** followed by **Pause**. **Time per step** offers 8, 15 or 25 s. The arrow controls pause autoplay, which stops at the last step and never starts audio.

| Step | Content |
|---|---|
| 1 · From signal to message | The two corpora and the path signal → symbols → bits → services. |
| 2 · See the IQ signal | Numerical I and Q components impaired by the channel. |
| 3 · Recover the symbols | Constellations before and after QPSK synchronization. |
| 4 · Correct the errors | Viterbi, Reed–Solomon and genuinely retained corrections. |
| 5 · See patterns in the bits | Comparison of folding at 256 and 259 bits. |
| 6 · Separate the 32 E1 timeslots | Activity across the multiplex timeslots. |
| 7 · Recover the services | SMS and an HTTP file from the multiservice corpus. |
| 8 · Listen to the voice corpus | Dialogue selection and reconstructed AB/BA/stereo playback. |
| 9 · Understand the scope of the results | Limits and the distinction between recorded evidence and simulations. |

The tour follows the **10 s** R3 multiservice corpus. Step 8 uses the **separate 38 s voice corpus**. Open **Where does this view come from?** to find sources and any use of the original reference.

**QPSK or 8PSK?** The multiservice and voice E1 campaigns use **QPSK: four phases, two bits per symbol**. **8PSK: eight phases, three bits per symbol** belongs to a separate classification study. A rotating or scattered constellation before synchronization is not enough to identify 8PSK.

## 5. Expert: choosing a mode and corpus

Enable **Expert mode**. **Historical experiment** distinguishes the one-second reference, the 10, 60 and 300 s R3 campaigns, the 38 s voice corpus, the 576 Monte-Carlo trials and the 90 ablation trials.

**Results Explorer** loads retained results without rerunning the modem; some views only compute display transformations. **Recorded Replay** follows an already reconstructed timeline. **Simulation** starts a separate new execution without replacing the selected historical experiment.

| Section | Use |
|---|---|
| 01 · Overview | Read bits, errors, erasures, CRC, services, time, memory and verdict. Open “Configuration, version and integrity”. |
| 02 · Satellite | View GEO geometry and Eutelsat 10B link-budget assumptions, with no real link. |
| 03 · IQ Signal | Select a retained diagnostic window: I/Q, FFT, Welch, waterfall, constellations and eye diagram. |
| 04 · Channel Coding | Inspect FEC stages, recorded measurements and provenance. |
| 05 · Binary Stream | Compare periods, FAS/NFAS, CRC-4, entropy and reliability. |
| 06 · E1 Multiplexer | Select a timeslot and export a reconstructed window. |
| 07 · Voice | Compare dialogues, waveforms, spectrograms and A-law integrity. |
| 08 · SS7 Signaling | Read ISUP events, CIC–TS mapping and MTP2/MTP3 units and upper layers. |
| 09 · Short Messages | Distinguish segments, transactions and complete reassembled messages. |
| 10 · Internet Services | Explore PPP/IP, TCP, the HTTP file and encrypted TLS transport. |
| 11 · Scientific Results | Choose Monte-Carlo, ablation, classification, interleaving or cross-layer results. |
| 12 · Documentation | View or download articles, guides and qualification reports. |

Historical views remain visible below the Simulation panel. For a **new job**, use its own results: historical plots do not automatically become that job's plots.

In **05 · Binary Stream → Temporal E1 explorer** or **06 · E1 Multiplexer**, click a map cell: the timeslot and shared cursor change, then replay pauses. Play advances reconstructed bits and reached events. TS0 shows FAS/CRC-4; TS1–TS8 provide PCM and the circuit's messages; TS16 shows SS7/SMS; TS17–TS24 share PPP/IP. Colour measures byte variation, not errors. The voice corpus remains separate. The button in Discovery step 6 opens this view. For a precise jump, set **Go to (s)** and click **Go to this time**. The display refreshes approximately once per second during playback; the raster shows at most 64 frames, not every frame crossed.

## 6. Listening to and replaying recorded results

To compare voices, choose **Results Explorer → Voice**, a conversation, then **Reconstruction** or **Decoded A-law reference**. Start the **AB**, **BA** or **Stereo** player: AB is on the left and BA on the right. **Plot direction** and **Reference and reconstruction spectrograms** compare the channels. Dialogue text and start times accompany the measurements.

The eight conversations are synthetic and multilingual; switching interface language does not translate their content. A-law equality measures byte integrity, not perceptual quality.

To follow the timeline, select a time-based experiment, then **Recorded Replay**. Use **Play**, **Pause**, **Resume**, **Stop**, **Beginning** and the **Seek time (s)** slider. **Replay speed** ranges from 0.25 to 8 times recorded speed. Select the direction and E1 timeslot for the 40 ms window following the cursor.

Replay recomputes neither channel nor receiver. Audio players retain their own controls and do not follow the global cursor. Monte-Carlo and ablation have no continuous reception timeline.

## 7. Launching and monitoring a new simulation

Before running the engine, `./start_gui.sh doctor` must report **ISOLATION_PASS**. A Bubblewrap failure does not justify disabling system protections. Recorded-results consultation is independent.

In **Expert mode → Simulation**, choose **Multiservice** or **38 s voice corpus / six segments**, then set parameters. Click **Run simulation** once. At most two jobs may remain active, including paused jobs.

| Parameter | Initial value and limits |
|---|---|
| Multiservice duration | 1 s; 0.05 to 300 s. Ignored for the voice scenario fixed at 38 s. |
| Es/N0 | 12 dB; −5 to 40 dB. |
| AWGN noise | Enabled; checkbox. |
| Frequency offset | 5,000 Hz; −90,000 to 90,000 Hz. |
| Timing offset | 3.25 samples; 0 to 100. |
| IQ imbalance | 0.02; −0.3 to 0.3. |
| Normalized DC offset | 0.002; −0.3 to 0.3. |
| Channel seed | 4,710,000; integer from 0 to 2,147,483,647. |

The duration describes the signal, **not the computation**. Wall time depends on machine and scenario; real-time execution is not guaranteed. Every new configuration remains experimental. The seed controls the channel, not the independent cryptographic randomness of new TLS sessions.

These terminal shortcuts also create a job:

```bash
./start_gui.sh simulate --seconds 1
```

```bash
./start_gui.sh voice
```

Each command prints an identifier and returns the prompt. Open the interface, choose **Simulation**, then select that identifier in **Local job**. Progress reports completed bursts. **Pause job**, **Resume job** and **Stop job** take effect at the next burst boundary. Resume applies to a job still paused, not one stopped, failed or interrupted by shutting down the machine.

The voice scenario retains six segments of **160/160/160/160/160/11 bursts per direction**: **811 per direction, 1,622 in total**. Acquisition restarts between segments; this is not continuous reception for 38 s. Retained voice bytes pass through the synthetic chain again, without a Git checkpoint change.

On completion, the panel offers the verdict, **Report in English**, **JSON result** and **Artifacts of this new reconstruction**. Select direction and file to listen to a WAV or download an artifact. These results stay attached to the job and do not replace the historical corpus.

## 8. Finding status, logs and files

Jobs default to **.private/r6/state/jobs/**. Keep this folder with the project to retain your experiments. Each `R5-…` subfolder contains:

| File | Purpose |
|---|---|
| `config.json` / `engine.json` | Configuration and version used. |
| `status.json` | State, progress and burst count. |
| `worker.log` | Native diagnostic; it may be empty during normal computation. |
| `result.json` | Final result when produced; absence during computation is normal. |
| Other artifacts | This execution's reconstructions and evidence; interface exports exclude TLS secrets. |

From a second terminal, **replace** `R5-...` with the identifier printed at launch:

```bash
JOB_ID='R5-...'
cat ".private/r6/state/jobs/$JOB_ID/status.json"
tail -n 60 ".private/r6/state/jobs/$JOB_ID/worker.log"
```

These commands read files without restarting or stopping the job. Do not edit receipts. The **Configuration and technical log** panel also provides relevant information.

States are `queued`, `running`, `paused`, `stopping` (stop requested), `stopped`, `completed` and `failed`. **completed is not a scientific PASS verdict**: read the result. Interrupted jobs never receive PASS.

## 9. Exporting and verifying

In Expert mode, the Plotly toolbar provides zoom, reset and SVG export; the expand button opens a larger view. **Export this chart and its data** provides an **Offline interactive chart** in HTML and the displayed **CSV data**.

In SS7 Signaling or Internet Services, use **Download PCAPNG capture**. **Open in local Wireshark** requires graphical Wireshark and a desktop on the server machine. Otherwise, open the downloaded file on your PC. **Authentic TShark output** shows the retained diagnostic. No real traffic is captured.

In Internet Services, **HTTP content** downloads the reconstructed file; its SHA-256 is shown. TLS means identification and recovery of encrypted transport, without decryption or access to secrets. In Documentation, choose a document then **Download PDF**.

To verify installed files and run tests:

```bash
./start_gui.sh verify
./start_gui.sh test
```

`verify` should report **PASS** with no failed file. A source copy without bundled dependencies may report **SOURCE_ONLY** with only authorized upstream payload files omitted; scientific evidence is not omitted. `test` runs the **76 historical tests** and the installed version's additional tests. The JUnit receipt is **.private/r6/state/test-results.xml**. These tests do not qualify every configurable simulation.

## 10. Windows with WSL2

**Windows/WSL2: NOT_TESTED.** No real Windows machine has been qualified. The engine remains on Linux. See [INSTALL_WINDOWS.md](INSTALL_WINDOWS.md) for prerequisites and limits. The launcher automatically changes neither Windows components, PowerShell policy nor Linux protections.

In PowerShell, check available and installed distributions. The VERSION column of the installed list must show 2 for Ubuntu:

```powershell
wsl --list --online
wsl --list --verbose
```

If WSL2 and Ubuntu are missing, installing these system components is an explicit choice, in administrator PowerShell:

```powershell
wsl --install -d Ubuntu-22.04
```

Restart if requested, create the Ubuntu account, then install the section 2 Linux prerequisites inside Ubuntu. This Windows procedure remains unqualified on a real machine.

After explicitly installing WSL2, Ubuntu and Linux prerequisites, open PowerShell in the extracted folder containing **Start-C2Spectrum.ps1**. First installation:

```powershell
.\Start-C2Spectrum.ps1 -Action Install
.\Start-C2Spectrum.ps1 -Action Doctor
.\Start-C2Spectrum.ps1 -Action Verify
.\Start-C2Spectrum.ps1
```

`Install` asks for confirmation before copying and installing inside Ubuntu; an existing destination is not overwritten. For subsequent starts, only the last command is needed. The Windows browser uses <http://localhost:8501>.

| Command or option | Effect |
|---|---|
| `.\Start-C2Spectrum.ps1 -Action Start` | Identical to launching without an action: background Linux server. |
| `.\Start-C2Spectrum.ps1 -Action Test` | Runs tests inside Ubuntu. |
| `.\Start-C2Spectrum.ps1 -Action Stop` | Stops the managed server and requests its jobs to stop. |
| `-Language FR` or `-Language EN` | Launcher-message language, separate from interface language. |
| `-Distribution Ubuntu-22.04` | Selects the Ubuntu WSL2 distribution. |
| `-Port 8502` | At startup, uses <http://localhost:8502>. |
| `-NoBrowser` | Does not automatically open the Windows browser. |

Example with English messages and another port:

```powershell
.\Start-C2Spectrum.ps1 -Action Start -Language EN -Port 8502
```

There is no PowerShell `Voice` action. Use the interface scenario or Linux commands in an Ubuntu terminal from **~/C2Spectrum-SAT-E1-R6**. Respect any security policy blocking the script: no bypass is prescribed.

## 11. Troubleshooting

| Symptom | Action |
|---|---|
| File or folder not found | Open the terminal in the folder containing the launcher, not the ZIP's parent folder. |
| Permission denied at launch | Check the file, then use `chmod u+x start_gui.sh`. |
| Setup required | Run `./start_gui.sh setup` in this copy. |
| Download / SHA-256 error | Read the FR/EN diagnostic, restore access to authorized sources, then rerun setup. Do not disable checks. |
| No browser opens | Open the printed URL; check that the server remains active. |
| Port 8501 already in use | Use the existing server if appropriate, or run `./start_gui.sh start --port 8502`. |
| voice only prints R5-… | Monitor the job in Simulation → Local job without launching it again. |
| Progress temporarily unchanged | Commands wait for the next burst boundary; inspect state and log. |
| Two active jobs | Pause does not free a slot; wait for completion or request a job to stop. |
| No sound | Press the intended player; check volume and browser tab. Tour autoplay does not start audio. |
| Capture unavailable | Check the corpus; a missing capture is not replaced by another campaign. |
| Bubblewrap failure | Retain the diagnostic without disabling isolation; consultation remains possible. |
| verify reports FAIL | Preserve files and report; compare with an intact copy of the same checkpoint. Do not rewrite the manifest to hide a difference. |

When reporting an issue, include the exact command, version, job identifier and relevant diagnostic. Remove personal paths; send neither TLS secrets nor private keys.

## 12. Scientific scope and sources

The R4 IQ diagnostic is the first AB burst from R3 10 s: **46.875 ms at 8 Msamples/s**. It is identified as a reference when the selection differs. Full IQ records of long campaigns are not invented. Views using ground truth are identified.

The voice corpus, created with eSpeak NG without recordings of people, is separate from R3 signaling. Its six segments and acquisition restarts are retained. Reconstruction with a known profile or one selected from a finite set is not general blind reconstruction.

The **576 Monte-Carlo trials** and **90 ablation trials** in the symbol domain do not traverse complete IQ synchronization. At **6 dB**, **0 failures in 96 trials** gives an exact **95% upper bound of 3.77%**, without proving a risk below 1%. The original **seven 8PSK failures** are retained. Profile B remains experimental, without DVB-S certification or hardware RF validation. A raster alone does not identify a protocol.

Zero observed errors do not imply a theoretical zero BER. After erasure, exports follow surviving bytes and their timeline may differ from the original. Source data never fill losses. Identifying TLS does not decrypt its content.

A proprietary source-available license applies to eligible contributions, with earlier MIT rights preserved: see [LICENSE](LICENSE), [R6_LICENSE_REVIEW.md](R6_LICENSE_REVIEW.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). None of these commands publishes content externally.

Canonical content: this Markdown. Editable derivatives: TeX and ODT; compiled PDF included. Official C2Spectrum v1.1 documentation standard, unchanged v1.0 foundation. Fonts: Inter → Noto Sans → Arial; IBM Plex Mono → DejaVu Sans Mono → Liberation Mono. Traceability and earlier editions: **evidence/r6_guide_commands/**.
