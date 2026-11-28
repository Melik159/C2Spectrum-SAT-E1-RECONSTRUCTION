# C2Spectrum SAT-E1 Laboratory

**R6 distribution candidate — owner review; not published.** [Français](README_FR.md).

An entirely synthetic satellite-communications laboratory: follow two E1 multiplexes from application services through coding and impaired IQ back to reconstructed services. The local bilingual interface includes twelve scientific views, recorded replay, synthetic speech and optional new simulations. No SDR, satellite connection or real communications are involved.

![Actual English interface](screenshots/EN_01.png)

## Scientific question

Can a receiver recover a coherent E1 multiservice workload from a controlled, impaired synthetic waveform while remaining isolated from generation truth? This project integrates established algorithms and reproducible evidence. It does not claim general blind reconstruction, a new FEC algorithm or hardware DVB-S certification.

```text
Synthetic services → E1 AB / BA → framing → scrambling → RS → interleaving
 → convolutional coding → QPSK / RRC → synthetic channel
 → isolated IQ receiver → FEC → E1 → voice / SS7 / SMS / IP / HTTP / TLS
                               evaluator compares retained references
```

## Start locally

Ubuntu 22.04 x86-64 is the reference platform. See [Linux installation](INSTALL_LINUX.md) for system prerequisites. After extraction, in the project directory:

```bash
./start_gui.sh setup
./start_gui.sh doctor
./start_gui.sh verify
./start_gui.sh
```

Open http://localhost:8501. Default mode is **Discovery**, a nine-step guided tour without new modem computation. Enable **Expert mode** for **Results Explorer**, **Recorded Replay** and **Simulation**. Replay follows saved events and E1 windows; Simulation explicitly starts a separate worker. Internet is unnecessary after installation. The portable archives include pinned Python packages and source/build prerequisites described in the guide; operating-system packages are installed explicitly by the user.

Windows users use [Windows WSL2 instructions](INSTALL_WINDOWS.md) and `Start-C2Spectrum.ps1`. Windows WSL2 is **NOT_TESTED**; script parsing on Linux is not Windows qualification. Native Windows execution is not implemented.

## Recorded scenarios and evidence

| Corpus | Scope |
|---|---|
| Historical 1 s | Short bidirectional IQ integration |
| R3 10 / 60 / 300 s | Complete experimental profile-B IQ chain in both directions |
| Voice 38 s | Eight synthetic bidirectional conversations; six acquisition segments per direction |
| Monte Carlo | 576 symbol-domain trials, not the full IQ synchronization chain |
| FEC ablation | 90 trials, three noise seeds per direction and energy point |
| Modulation catalogue | 40 finite hypotheses, seven retained 8PSK failures |

R3 compared 1,515,520,000 E1 bits with no observed errors/erasures at its specified condition. That observation does not prove zero BER. At 6 dB the separate Monte-Carlo experiment observed 0 failures in 96 trials; its exact two-sided 95% upper failure-probability bound is 3.77%. Historical scientific qualification remains **PARTIAL**.

The voice corpus carries 77,824,000 E1 bits per direction. Its sixteen A-law streams match their references exactly. The 38 seconds consist of six segments (160/160/160/160/160/11 bursts); receiver acquisition restarts between segments. Voice evidence is separate from historical multiservice IP/TLS captures. TLS recovery identifies encrypted transport and provides no secrets or decryption.

## Interface and reproducibility

See [English guide](USER_GUIDE_EN.md), [French guide](USER_GUIDE_FR.md), [platform matrix](R6_PLATFORM_QUALIFICATION.csv), [release readiness](R6_RELEASE_READINESS.md) and the bilingual article sources. Actual screenshots are generated with Playwright.

```bash
./start_gui.sh test                 # Historical and GUI tests
./start_gui.sh voice                # Explicit full segmented voice IQ execution
./start_gui.sh simulate --seconds 1 # Explicit short experiment
./start_gui.sh verify               # Distribution and scientific-artifact hashes
./start_gui.sh stop                 # Stop this distribution's background server
```

**To listen immediately:** Discovery step 8, or Expert mode → Results Explorer → Voice. `voice` starts a new background computation and prints an identifier; it is not an audio playback command. Monitor it in Expert mode → Simulation → Local job. The [complete command guide (PDF)](USER_GUIDE_EN.pdf) also covers installation, stopping, logs and exports.

**To follow the E1 traffic:** Discovery step 6 → **Explore timeslots over time**, or Expert → **Binary Stream / E1 Multiplexer**. Click a timeslot and time on the activity map, then play the retained chronology. The shared cursor links actual E1 bits, FAS/CRC-4, PCM, ISUP and SMS events, and the aggregate PPP/IP channel. This is recorded replay, not live RF reception; byte variation is not an error rate or protocol detector.

New runs go into `.private/r6/state/jobs/`. Receiver isolation fails closed: never disable Bubblewrap checks to make an experiment pass. New TLS sessions use cryptographic randomness, so the channel seed alone cannot reproduce fresh TLS bytes. Replay of recorded receiver E1 preserves those bytes. Original scientific modules, payload arrays, reconstructed captures and audio are tracked separately from anonymized metadata derivatives.

## Distribution and rights

This directory is assembled from an explicit file allowlist; it contains no private Git history. [Privacy audit](R6_PRIVACY_AUDIT.md) distinguishes historical preservation from public anonymization. [License review](R6_LICENSE_REVIEW.md) records the selected proprietary source-available direction and remaining final review. A candidate archive is not a license grant or permission to publish C2Spectrum assets. See [LICENSE](LICENSE), [third-party notices](THIRD_PARTY_NOTICES.md) and [security scope](SECURITY.md). No remote repository has been created.

Integrity reports distinguish a source checkout (upstream archives omitted from Git) from a complete offline bundle. A partially missing or altered offline payload fails verification. All payload hashes remain listed in the manifest.
