"""
Jarvis smart-speaker pipeline.

Runs on a host computer (laptop / Raspberry Pi class machine) — not on a
microcontroller. The host handles wake-word detection, audio capture, the
Gemini call, and TTS playback; the speaker enclosure is a passive analog
amplifier (LM386 / TDA2030) driving the speaker drivers from the host's
audio output.

Flow:  Picovoice ("Jarvis") -> record 5s of audio ->
       Gemini 2.5 Flash (Vertex AI, multimodal, Google Search tool enabled) ->
       Google Cloud TTS -> playback through the speaker.
"""

import os
import time
import sounddevice as sd
import numpy as np
from scipy.io.wavfile import write
from playsound import playsound
from google.cloud import texttospeech

# The NEW Unified SDK
from google import genai
from google.genai import types

import pvporcupine
from pvrecorder import PvRecorder

# --- CONFIGURATION ---
# Load sensitive keys from keys.py
try:
    from keys import *
except ImportError:
    print("Error: keys.py not found! Please create it.")
    exit()
MODEL_NAME = "gemini-2.5-flash"

# Recording Config
SAMPLE_RATE = 48000
RECORDING_DURATION = 5
INPUT_FILENAME = "temp_input.wav"
OUTPUT_FILENAME = "response.mp3"

# --- INITIALIZATION ---
print(f"Initializing Google Gen AI Client (Project: {GCP_PROJECT_ID})...")

# This connects using your gcloud login (vertexai=True)
client = genai.Client(
    vertexai=True,
    project=GCP_PROJECT_ID,
    location=GCP_LOCATION
)

# --- FUNCTIONS ---

def get_gemini_response(audio_filename):
    """Sends audio directly to Gemini using the Unified SDK."""
    print(f"1. Sending audio to Gemini ({MODEL_NAME})...")
    
    try:
        # 1. Load audio bytes
        with open(audio_filename, "rb") as f:
            audio_bytes = f.read()

        # 2. Configure the Search Tool (New Syntax)
        # This enables the "Jarvis" capability to search the web
        google_search_tool = types.Tool(
            google_search=types.GoogleSearch()
        )

        # 3. Generate Content
        # We send the audio bytes directly (Multimodal)
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_bytes(
                            data=audio_bytes,
                            mime_type="audio/wav"
                        ),
                        types.Part.from_text(
                            text="Listen to this audio. You are Jarvis, a helpful AI assistant. Answer concisely. If asked about current events, use your search tool."
                        )
                    ]
                )
            ],
            config=types.GenerateContentConfig(
                tools=[google_search_tool],
                response_modalities=["TEXT"]
            )
        )
        
        # 4. Extract Text
        if response.text:
            print(f"   -> Response: {response.text}")
            return response.text
        else:
            print("   -> Model returned no text (possibly blocked or empty).")
            return "I heard you, but I couldn't generate a response."

    except Exception as e:
        print(f"   -> AI Error: {e}")
        return "I'm having trouble accessing my brain right now."

def synthesize_speech(text, output_filename):
    """Converts text to speech using Google Cloud TTS."""
    print(f"2. Synthesizing speech...")
    try:
        client_tts = texttospeech.TextToSpeechClient()
        input_text = texttospeech.SynthesisInput(text=text)
        
        # "Journey" voices are the most human-like
        voice = texttospeech.VoiceSelectionParams(
            language_code="en-US",
            name="en-US-Journey-D", 
            ssml_gender=texttospeech.SsmlVoiceGender.MALE
        )
        audio_config = texttospeech.AudioConfig(
            audio_encoding=texttospeech.AudioEncoding.MP3
        )
        
        response = client_tts.synthesize_speech(
            input=input_text, voice=voice, audio_config=audio_config
        )

        with open(output_filename, "wb") as out:
            out.write(response.audio_content)
        print(f"   -> Saved audio to {output_filename}")
    except Exception as e:
        print(f"   -> TTS Error: {e}")

def play_audio(filename):
    print(f"3. Playing response...")
    try:
        playsound(filename)
    except Exception as e:
        print(f"   -> Playback Error: {e}")

def record_command(duration, fs, filename):
    print("   (Get ready...)")
    time.sleep(0.5)
    print("🔴 LISTENING... SPEAK NOW!")
    
    recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32')
    sd.wait()
    print("   (Processing...)")
    
    scaled = np.int16(recording / np.max(np.abs(recording)) * 32767)
    write(filename, fs, scaled)

# --- MAIN LOOP ---

def main():
    porcupine = None
    recorder = None
    try:
        porcupine = pvporcupine.create(
            access_key=PICOVOICE_ACCESS_KEY,
            keywords=['jarvis']
        )
        recorder = PvRecorder(device_index=-1, frame_length=porcupine.frame_length)
        recorder.start()

        print(f"⚡ SYSTEM READY. Say 'Jarvis'...")

        while True:
            pcm = recorder.read()
            keyword_index = porcupine.process(pcm)

            if keyword_index == 0:
                print("\n✨ Wake word detected!")
                recorder.stop()

                # 1. Record
                record_command(RECORDING_DURATION, SAMPLE_RATE, INPUT_FILENAME)

                # 2. AI (Audio -> Text Response)
                response_text = get_gemini_response(INPUT_FILENAME)

                if response_text:
                    # 3. TTS
                    synthesize_speech(response_text, OUTPUT_FILENAME)
                    
                    # 4. Play
                    play_audio(OUTPUT_FILENAME)

                print("\n⚡ Listening for 'Jarvis'...")
                recorder.start()

    except KeyboardInterrupt:
        print("\nSystem shutting down.")
    except Exception as e:
        print(f"Critical Error: {e}")
    finally:
        if recorder: recorder.delete()
        if porcupine: porcupine.delete()

if __name__ == "__main__":
    main()