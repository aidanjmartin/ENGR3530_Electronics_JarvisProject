# Jarvis Smart Speaker — ENGR 3530 Electronics Project

A custom smart speaker that wakes on the word "Jarvis", sends the user's
spoken question to Google's Gemini model (with web search enabled), and
plays the reply back through a hand-built analog amplifier driving the
speaker drivers.

> **Note on the implementation:** an ESP32 was *not* used. The original
> plan called for one, but the final build runs the entire software
> pipeline on a host computer (laptop) and uses the speaker enclosure
> purely as an analog audio output stage. The enclosure houses the
> amplifier circuitry and the drivers; the host does all the listening,
> reasoning, and speaking.

## How it works

```
   ┌─────────────────────┐                    ┌──────────────────────┐
   │  Host computer      │   3.5 mm audio →   │  Speaker enclosure   │
   │  ─────────────      │ ─────────────────► │  ──────────────────  │
   │  • Picovoice wake   │                    │  • LM386 / TDA2030   │
   │    word ("Jarvis")  │                    │    amplifier board   │
   │  • Mic capture      │                    │  • 4" woofer +       │
   │  • Gemini 2.5 Flash │                    │    tweeter           │
   │    (Vertex AI)      │                    │  • 9 V battery PSU   │
   │  • Google Cloud TTS │                    │                      │
   └─────────────────────┘                    └──────────────────────┘
```

1. **Wake word** — `pvporcupine` listens for "Jarvis" on the host mic.
2. **Capture** — 5 seconds of audio are recorded with `sounddevice`.
3. **Reason** — the WAV is sent multimodally to `gemini-2.5-flash` on
   Vertex AI; the Google Search tool is enabled so it can answer about
   current events.
4. **Speak** — the response text is synthesized with Google Cloud TTS
   (`en-US-Journey-D` voice) and played back through the host's audio
   output, which feeds the amplifier inside the speaker.

## Hardware

| Stage          | Part         | Notes                                            |
| -------------- | ------------ | ------------------------------------------------ |
| Pre-amp / mono | LM386N-4     | Mixes L/R via 1 kΩ resistors → mono              |
| Power amp      | TDA2030      | Drives the woofer; 12–24 V supply per datasheet  |
| Power          | 9 V battery  | Powers the LM386 stage (see schematic)           |
| Drivers        | 4" + tweeter | Mounted in a 3D-printed / machined enclosure     |

Schematics and CAD live in `images/`:

| File                          | What it is                            |
| ----------------------------- | ------------------------------------- |
| `images/lm386.png`            | LM386 mono pre-amp schematic           |
| `images/tda_2030.png`         | TDA2030 power-amp schematic            |
| `images/speaker_cad.png`      | Enclosure CAD with dimensions          |
| `images/speaker_phase1.jpg`   | Internal wiring during assembly        |
| `images/speaker.jpg`          | Finished build                         |

![Finished speaker](images/speaker.jpg)

## Running the software

```bash
cd scripts
python3 -m venv ../venv
source ../venv/bin/activate
pip install sounddevice numpy scipy playsound pvporcupine pvrecorder \
            google-cloud-texttospeech google-genai

cp keys.py.example keys.py        # then edit keys.py with your own keys
gcloud auth application-default login   # for Vertex AI + TTS

python process_audio.py
```

`keys.py` is git-ignored. Required values:

- `PICOVOICE_ACCESS_KEY` — from <https://console.picovoice.ai/>
- `GCP_PROJECT_ID`       — your Google Cloud project ID
- `GCP_LOCATION`         — e.g. `us-central1`

## Repo layout

```
.
├── README.md
├── .gitignore
├── images/                  # build photos, schematics, CAD
└── scripts/
    ├── process_audio.py     # main pipeline
    └── keys.py.example      # template — copy to keys.py locally
```
