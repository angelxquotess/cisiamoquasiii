"""Voce OFFLINE: STT con Vosk + TTS con pyttsx3 (nessuna connessione internet richiesta)"""
import os
import json
import queue
import threading
import sounddevice as sd
import numpy as np
from typing import Optional

import config

# --- TTS Offline con pyttsx3 ---
_pyttsx_engine = None
_tts_lock = threading.Lock()

try:
    import pyttsx3
    _pyttsx_engine = pyttsx3.init()
    # Cerca voce italiana
    voices = _pyttsx_engine.getProperty("voices")
    for v in voices:
        voice_str = (v.name or "").lower() + (v.id or "").lower()
        if any(t in voice_str for t in ["italian", "italia", "it_", "it-"]):
            _pyttsx_engine.setProperty("voice", v.id)
            break
    _pyttsx_engine.setProperty("rate", config.TTS_RATE)
    _pyttsx_engine.setProperty("volume", config.TTS_VOLUME)
    print("[tts] pyttsx3 OFFLINE attivo")
except Exception as e:
    print(f"[tts] pyttsx3 non disponibile: {e}")
    _pyttsx_engine = None


def speak(text: str):
    """Sintetizza e riproduce OFFLINE con pyttsx3."""
    text = (text or "").strip()
    if not text:
        return

    # Stampa SEMPRE la risposta cosi' l'utente la legge anche se la TTS fallisce
    print(f"< Jarvis: {text}")

    if _pyttsx_engine is not None:
        try:
            with _tts_lock:
                _pyttsx_engine.say(text)
                _pyttsx_engine.runAndWait()
        except Exception as e:
            print(f"[tts] errore: {e}")


# --- STT Offline con Vosk ---
_vosk_model = None
_vosk_recognizer = None

try:
    from vosk import Model, KaldiRecognizer

    # Cerca modello Vosk
    model_path = config.VOSK_MODEL_PATH
    if not model_path or not os.path.isdir(model_path):
        # Cerca nella cartella models/
        possible_paths = [
            config.ROOT / "models" / "vosk-model-small-it-0.22",
            config.ROOT / "models" / "vosk-model-it-0.22",
            config.ROOT / "models" / "vosk-model-small-en-us-0.15",
        ]
        for p in possible_paths:
            if p.exists():
                model_path = str(p)
                break

    if model_path and os.path.isdir(model_path):
        _vosk_model = Model(model_path)
        _vosk_recognizer = KaldiRecognizer(_vosk_model, 16000)
        _vosk_recognizer.SetWords(True)
        print(f"[stt] Vosk OFFLINE attivo ({model_path})")
    else:
        print("[stt] Modello Vosk non trovato. Usa: python download_vosk.py")
except Exception as e:
    print(f"[stt] Vosk non disponibile: {e}")


def listen_once(timeout: Optional[float] = None, phrase_time_limit: Optional[float] = 8.0) -> str:
    """Ascolta una frase OFFLINE con Vosk e restituisce testo.

    Args:
        timeout: tempo massimo TOTALE di ascolto (None = nessun limite).
        phrase_time_limit: tempo massimo della singola frase (None = nessun limite).
    """
    if _vosk_recognizer is None:
        print("[stt] Vosk non configurato")
        return ""

    import time

    # Normalizza i parametri: None significa "nessun limite"
    # Usa math.inf per poter sempre fare il confronto > senza eccezioni.
    timeout_val = float(timeout) if timeout is not None else float("inf")
    phrase_limit_val = float(phrase_time_limit) if phrase_time_limit is not None else float("inf")

    try:
        q = queue.Queue()

        def callback(indata, frames, time_info, status):
            if status:
                # Status pu\u00f2 essere "input overflow" etc. - non grave
                pass
            q.put(bytes(indata))

        # Registra audio
        with sd.RawInputStream(samplerate=16000, blocksize=8000, dtype='int16',
                               channels=1, callback=callback):
            print("[stt] in ascolto...")
            _vosk_recognizer.Reset()

            silence_threshold = 0.8   # secondi di silenzio dopo aver iniziato a parlare
            silence_time = 0.0
            recording_started = False

            start_time = time.time()
            phrase_start = None

            while True:
                now = time.time()
                # Timeout TOTALE (anche prima che si inizi a parlare)
                if (now - start_time) > timeout_val:
                    break
                # Limite durata frase (dall'inizio del parlato)
                if phrase_start is not None and (now - phrase_start) > phrase_limit_val:
                    break

                try:
                    data = q.get(timeout=0.1)
                except queue.Empty:
                    continue

                if _vosk_recognizer.AcceptWaveform(data):
                    result = json.loads(_vosk_recognizer.Result())
                    text = result.get("text", "").strip()
                    if text:
                        return text
                else:
                    partial = json.loads(_vosk_recognizer.PartialResult())
                    partial_text = partial.get("partial", "")
                    if partial_text:
                        if not recording_started:
                            recording_started = True
                            phrase_start = time.time()
                        silence_time = 0.0
                    elif recording_started:
                        silence_time += 0.1
                        if silence_time > silence_threshold:
                            break

            # Risultato finale
            result = json.loads(_vosk_recognizer.FinalResult())
            text = result.get("text", "").strip()
            return text

    except Exception as e:
        print(f"[stt] errore: {e}")
        return ""


def calibrate():
    """Calibrazione (non necessaria per Vosk, ma manteniamo per compatibilit\u00e0)."""
    print("[stt] Vosk pronto (nessuna calibrazione necessaria)")
