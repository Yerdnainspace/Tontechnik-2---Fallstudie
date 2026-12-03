"""Tontechnik 2 – Praxisproblem 2
3AFC-Hörversuch und Auswertung (Aufgaben C und D).
"""

from pathlib import Path
from datetime import datetime
import csv
import random
import time
import numpy as np
import soundfile as sf
import sounddevice as sd

# ============================================================
# 1. Einstellungen und Dateipfade
# ============================================================

base = Path(__file__).resolve().parent
stimuli_path = base / "Hoerbeispiele"
output_path = base / "Ergebnisse"

# Ordnernamen der bereits erzeugten Hörbeispiele
signalarten = ["Trompete.wav", "Sprache_weiblich", "Percussions.wav"]
clip_db = np.arange(0.25, 10, 0.25)
pause = 0.7     # Pause zwischen den Signalen in Sekunden
max_trials = 30
anzahl_umkehrpunkte = 8


# ============================================================
# 2. Audiodateien laden und abspielen
# ============================================================

def load_stimuli(signalart):
    """Lädt Referenz und verfügbare Clip-Stufen von 0,25 bis 10 dB.
    Rückgabe: Referenz, Abtastrate, Dictionary mit Pegeln und Signalen.
    """
    folder = stimuli_path / signalart
    reference, fs = sf.read(folder / "Referenz.wav")
    stimuli = {}

    for db in clip_db:
        path = folder / f"Clip_{db:05.2f}_dB.wav"
        audio, rate = sf.read(path)
        if rate != fs or audio.shape != reference.shape:
            raise ValueError(f"Abtastrate oder Länge/Kanäle abweichend: {path.name}")
        stimuli[db] = audio

    if len(stimuli) < 2:
        raise ValueError(f"Zu wenige Clip-Stufen für {signalart}.")
    return reference, fs, stimuli


def play(audio, fs):
    """Spielt ein Audiosignal vollständig ab und wartet danach kurz."""
    sd.play(audio, fs)
    sd.wait()
    time.sleep(pause)


def trial(reference, stimulus, fs):
    """Spielt drei Signale in zufälliger Reihenfolge ab.
    Rückgabe: Position des Testsignals, Antwort der Versuchsperson.
    """
    position = random.randint(1, 3)
    for i in range(1, 4):
        print(f"Signal {i}", flush=True)
        play(stimulus if i == position else reference, fs)

    answer = input("Welches Signal war anders? (1/2/3): ").strip()
    while answer not in ("1", "2", "3"):
        answer = input("Bitte 1, 2 oder 3 eingeben: ").strip()
    return position, int(answer)


# ============================================================
# 3. Adaptiver Hörversuch (2-down-1-up)
# ============================================================

def hearing_test(signalart, reference, fs, stimuli, writer, logfile):
    """Ermittelt eine ungefähre Schwelle für eine Signalart.
    Schreibt alle Durchgänge in die CSV-Datei. Rückgabe: Schwelle
    in dB (oder None bei fehlender Konvergenz), Anzahl der Umkehrpunkte.
    """
    levels = sorted(stimuli)
    index = len(levels) - 1
    correct_count = 0
    last_direction = 0
    reversals = []

    print(f"\nSignalart: {signalart}")
    input("Training: Enter drücken.")
    print("Unverzerrte Referenz:")
    play(reference, fs)
    print("Stark verzerrtes Beispiel:")
    play(stimuli[levels[-1]], fs)
    input("Enter drücken, um die Messung zu starten.")

    for number in range(1, max_trials + 1):
        db = levels[index]
        print(f"\nDurchgang {number}")
        position, answer = trial(reference, stimuli[db], fs)
        correct = answer == position
        next_index = index

        if correct:
            correct_count += 1
            if correct_count == 2:
                next_index = max(0, index - 1)
                correct_count = 0
        else:
            correct_count = 0
            next_index = min(len(levels) - 1, index + 1)

        direction = next_index - index
        reversal = False
        if direction != 0:
            if last_direction != 0 and direction != last_direction:
                reversals.append(db)
                reversal = True
            last_direction = direction

        writer.writerow([signalart, number, db, position, answer,
                         int(correct), int(reversal), levels[next_index]])
        logfile.flush()
        index = next_index

        if len(reversals) >= anzahl_umkehrpunkte:
            return float(np.median(reversals[-6:])), len(reversals)

    return None, len(reversals)


# ============================================================
# 4. Durchführung und Speicherung
# ============================================================

def run_test():
    """Führt den Hörversuch für alle Signalarten durch und speichert Ergebnisse."""
    person = input("ID der Versuchsperson: ").strip()
    if not person or not all(c.isalnum() or c in "_-" for c in person):
        print("Bitte eine ID aus Buchstaben, Zahlen, - oder _ verwenden.")
        return

    output_path.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = output_path / f"{person}_{timestamp}_durchgaenge.csv"
    summary_path = output_path / f"{person}_{timestamp}_schwellen.csv"

    # Dateien vor Versuchsbeginn prüfen und laden
    order = signalarten.copy()
    data = {name: load_stimuli(name) for name in order}
    random.shuffle(order)
    results = []

    print("\nDrei Signale werden abgespielt. Wähle das abweichende Signal.")
    print("Auch wenn du keinen Unterschied hörst, wähle 1, 2 oder 3.")
    print("Stelle eine angenehme Lautstärke ein und behalte sie bei.")

    with log_path.open("w", newline="", encoding="utf-8-sig") as logfile, \
         summary_path.open("w", newline="", encoding="utf-8-sig") as summary:
        writer = csv.writer(logfile, delimiter=";")
        writer.writerow(["Signalart", "Trial", "Clip_dB", "Position", "Antwort",
                         "Richtig", "Umkehrpunkt", "Naechster_Clip_dB"])
        summary_writer = csv.writer(summary, delimiter=";")
        summary_writer.writerow(["Signalart", "Schwelle_dB", "Umkehrpunkte", "Status"])

        for name in order:
            reference, fs, stimuli = data[name]
            threshold, count = hearing_test(name, reference, fs, stimuli, writer, logfile)
            status = "geschaetzt" if threshold is not None else "nicht_konvergiert"
            summary_writer.writerow([name, threshold, count, status])
            summary.flush()
            results.append((name, threshold))
            print("Messung abgeschlossen.")

    print("\nHörversuch beendet. Ergebnisse:")
    for name, threshold in results:
        if threshold is None:
            print(f"{name}: Keine zuverlässige Schätzung im Testbereich.")
        else:
            print(f"{name}: {threshold:.2f} dB")
    print(f"Protokoll: {log_path}")
    print(f"Schwellen: {summary_path}")


# ============================================================
# 5. Auswertung der Gruppenmessungen
# ============================================================

def evaluate_results():
    """Liest die letzte Messung jeder VP und berechnet Mittelwert und
    Stichprobenstandardabweichung je Signalart. Zeigt ein Vergleichsdiagramm.
    Nicht konvergierte Messungen werden separat gezählt und ausgeschlossen.
    """
    import matplotlib.pyplot as plt

    literature = {"Klavier": 1.0, "Sprache_weiblich": 1.5, "Perkussion": 7.1}
    # Dateinamen enthalten ID und Zeitstempel; neueste Messung pro ID verwenden.
    latest = {}
    for path in sorted(output_path.glob("*_schwellen.csv")):
        person = path.stem.rsplit("_", 4)[0]
        latest[person] = path

    if not latest:
        print("Noch keine Hörversuche gespeichert.")
        return

    names = signalarten.copy()
    results = {name: [] for name in names}
    missing = {name: 0 for name in names}
    for path in latest.values():
        with path.open(encoding="utf-8-sig", newline="") as logfile:
            rows = {row["Signalart"]: row for row in csv.DictReader(logfile, delimiter=";")}
            for name in names:
                row = rows.get(name)
                if row and row["Status"] == "geschaetzt" and row["Schwelle_dB"]:
                    results[name].append(float(row["Schwelle_dB"]))
                else:
                    missing[name] += 1

    print("\nGruppenauswertung (letzte Messung je VP):")
    for i, name in enumerate(names):
        values = results[name]
        if values:
            mean = np.mean(values)
            std = np.std(values, ddof=1) if len(values) > 1 else None
            print(f"{name}: {mean:.2f} dB, n={len(values)}, ohne Schwelle={missing[name]}")
            if std is not None:
                print(f"  Standardabweichung: {std:.2f} dB")
            else:
                print("  Standardabweichung nicht bestimmbar (n=1).")
            plt.bar(i - 0.18, mean, width=0.36, yerr=std, capsize=4,
                    color="tab:blue", label="Eigener Versuch" if i == 0 else None)
        else:
            print(f"{name}: keine gültige Schwelle, fehlend={missing[name]}")
        if name in literature:
            plt.bar(i + 0.18, literature[name], width=0.36, color="tab:orange",
                    label="Schultz et al. (2008), ca." if i == 0 else None)

    plt.xticks(range(len(names)), names)
    plt.ylabel("Übersteuerungspegel in dB")
    plt.title("Vergleich der Erkennungsschwellen")
    from matplotlib.patches import Patch
    plt.legend(handles=[Patch(color="tab:blue", label="Eigener Versuch (± SD)"),
                        Patch(color="tab:orange", label="Schultz et al. (2008), ca.")])
    plt.tight_layout()
    plt.show()


# ============================================================
# 6. Terminalmenü und Programmstart
# ============================================================

def main():
    """Steuert Hörversuch und Auswertung über das Terminal."""
    while True:
        print("\n--- Tontechnik 2: Praxisproblem 2 ---")
        print("1 - Hörversuch starten")
        print("2 - Gruppenergebnisse auswerten")
        print("0 - Programm beenden")
        choice = input("Auswahl: ").strip()

        try:
            if choice == "1":
                run_test()
            elif choice == "2":
                evaluate_results()
            elif choice == "0":
                break
            else:
                print("Ungültige Eingabe.")
        except (OSError, ValueError, RuntimeError) as error:
            print(f"Fehler: {error}")


if __name__ == "__main__":
    main()
