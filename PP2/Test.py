"""Tontechnik 2 – Praxisproblem 2: Erzeugung von Clipping-Stimuli."""

from pathlib import Path
import numpy as np
import soundfile as sf
import pyloudnorm as pyln

# ============================================================
# 1. Einstellungen und Dateipfade
# ============================================================

base = Path(__file__).resolve().parent
input_path = base / "Ergänzendes Material"
output_path = base / "Hoerbeispiele"
files = ["Trompete.wav", "Sprache_weiblich.wav", "Percussions.wav"]
clip_db = [0.25, 0.5, 0.75, 1, 2, 4, 6, 8, 12, 16, 20, 24, 28, 32]
duration = 3.0  # Sekunden
start = 0.0     # Startzeit des Ausschnitts in Sekunden

# ============================================================
# 2. Funktionen zur Signalverarbeitung
# ============================================================

def load_reference(path):
    """Liest eine WAV-Datei ein und normiert einen Ausschnitt auf Peak 1.

    path: Pfad zur Audiodatei
    Rückgabe: Referenzsignal (float64), Abtastrate in Hz
    """
    audio, fs = sf.read(path, dtype="float64")
    audio = audio[int(start * fs):int((start + duration) * fs)]
    if len(audio) < int(duration * fs):
        raise ValueError(f"Ausschnitt zu kurz: {path.name}")
    peak = np.max(np.abs(audio))
    if peak == 0:
        raise ValueError(f"Signal ist stumm: {path.name}")
    return audio / peak, fs


def hard_clipping(reference, gain_db):
    """Verstärkt ein Referenzsignal und begrenzt es auf [-1, 1].

    reference: auf Peak 1 normiertes Signal
    gain_db: Übersteuerungspegel in dB
    Rückgabe: geclipptes Signal
    """
    gain = 10 ** (gain_db / 20)
    amplified = reference * gain
    return np.clip(amplified, -1.0, 1.0)


def loudness_match(reference, stimulus, fs):
    """Passt die integrierte Lautheit gemäß BS.1770 an die Referenz an.

    reference: unverzerrtes Referenzsignal
    stimulus: geclipptes Signal
    fs: Abtastrate in Hz
    Rückgabe: lautheitsangepasster Stimulus
    """
    meter = pyln.Meter(fs)
    L_ref = meter.integrated_loudness(reference)
    L_stim = meter.integrated_loudness(stimulus)
    if not np.isfinite([L_ref, L_stim]).all():
        raise ValueError("Lautheit nicht bestimmbar. Ausschnitt prüfen.")
    # Gleiche Verstärkung wie pyln.normalize.loudness, ohne Peak-Begrenzung.
    return stimulus * 10 ** ((L_ref - L_stim) / 20)

# ============================================================
# 3. Hörbeispiele erzeugen und exportieren
# ============================================================

def main():
    """Erzeugt und speichert Referenz und Clipping-Stimuli je Signalart."""
    for filename in files:
        path = input_path / filename
        if not path.is_file():
            print(f"Datei fehlt: {path}")
            continue

        reference, fs = load_reference(path)
        folder = output_path / path.stem
        folder.mkdir(parents=True, exist_ok=True)

        stimuli = [("Referenz.wav", reference)]
        for db in clip_db:
            clipped = hard_clipping(reference, db)
            matched = loudness_match(reference, clipped, fs)
            stimuli.append((f"Clip_{db:05.2f}_dB.wav", matched))

        # Gemeinsamer Sicherheitsfaktor für alle Dateien einer Signalart.
        max_peak = max(np.max(np.abs(audio)) for _, audio in stimuli)
        factor = min(1.0, 10 ** (-1 / 20) / max_peak)

        for name, audio in stimuli:
            sf.write(folder / name, audio * factor, fs, subtype="PCM_24")

        print(f"{filename}: {len(stimuli)} Dateien gespeichert.")


if __name__ == "__main__":
    main()
