"""
DICOM Tag Updater fuer quantitative SPECT-Dateien
Aktualisiert PatientWeight und RadionuclideTotalDose in allen DICOM-Dateien im input-Ordner.
"""

import os
import shutil
import pydicom
from pydicom.sequence import Sequence


def get_float_input(prompt: str) -> float:
    while True:
        try:
            value = float(input(prompt))
            if value <= 0:
                print("  Wert muss groesser als 0 sein.")
                continue
            return value
        except ValueError:
            print("  Ungueltige Eingabe. Bitte eine Zahl eingeben.")


def get_optional_patient_id() -> str | None:
    """Fragt nach einer neuen Patient ID. Leerzeile überspringt die Änderung."""
    value = input("\nNeue Patient ID (leer lassen zum Überspringen): ").strip()
    return value if value else None


def find_dicom_files(input_dir: str) -> list[tuple[str, str]]:
    """Findet alle .dcm-Dateien rekursiv. Gibt Liste von (absoluter_pfad, relativer_pfad) zurueck."""
    results = []
    for root, _, files in os.walk(input_dir):
        for filename in files:
            if filename.lower().endswith(".dcm"):
                abs_path = os.path.join(root, filename)
                rel_path = os.path.relpath(abs_path, input_dir)
                results.append((abs_path, rel_path))
    return results


def update_dicom_file(
    src_path: str,
    dst_path: str,
    weight_kg: float,
    activity_mbq: float,
    patient_id: str | None = None,
) -> dict:
    """Laedt DICOM, aktualisiert Tags, speichert in dst_path. Gibt alte/neue Werte zurueck."""
    ds = pydicom.dcmread(src_path)

    old_weight = str(ds.get("PatientWeight", "nicht vorhanden"))

    # PatientID (0010,0020)
    old_patient_id = None
    if patient_id is not None:
        old_patient_id = str(ds.get("PatientID", "nicht vorhanden"))
        ds.PatientID = patient_id

    # PatientWeight (0010,1030) in kg
    ds.PatientWeight = f"{weight_kg:.3f}"

    # RadionuclideTotalDose (0018,1074) in Bq
    activity_bq = activity_mbq * 1_000_000.0
    old_dose = "nicht vorhanden"

    rp_seq_tag = pydicom.tag.Tag(0x0054, 0x0016)
    if rp_seq_tag in ds:
        rp_seq = ds[rp_seq_tag].value
        if len(rp_seq) > 0:
            item = rp_seq[0]
            dose_tag = pydicom.tag.Tag(0x0018, 0x1074)
            old_dose = str(item.get("RadionuclideTotalDose", "nicht vorhanden"))
            item.RadionuclideTotalDose = f"{activity_bq:.1f}"
    else:
        print(f"  WARNUNG: RadiopharmaceuticalInformationSequence nicht gefunden in {os.path.basename(src_path)}")

    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    ds.save_as(dst_path)

    return {
        "old_weight": old_weight,
        "new_weight": f"{weight_kg:.3f} kg",
        "old_dose": old_dose,
        "new_dose": f"{activity_bq:.1f} Bq ({activity_mbq} MBq)",
        "old_patient_id": old_patient_id,
        "new_patient_id": patient_id,
    }


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(script_dir, "input")
    output_dir = os.path.join(script_dir, "output")

    if not os.path.isdir(input_dir):
        print(f"Fehler: input-Ordner nicht gefunden: {input_dir}")
        return

    print("=" * 60)
    print("  DICOM Tag Updater - Quantitative SPECT")
    print("=" * 60)

    weight_kg = get_float_input("\nKoerpergewicht (kg): ")
    activity_mbq = get_float_input("Injizierte Aktivitaet (MBq): ")
    patient_id = get_optional_patient_id()

    dicom_files = find_dicom_files(input_dir)
    if not dicom_files:
        print("\nKeine .dcm-Dateien im input-Ordner gefunden.")
        return

    print(f"\n{len(dicom_files)} DICOM-Datei(en) gefunden. Starte Verarbeitung...\n")

    for abs_path, rel_path in dicom_files:
        dst_path = os.path.join(output_dir, rel_path)
        print(f"  Verarbeite: {rel_path}")
        try:
            changes = update_dicom_file(abs_path, dst_path, weight_kg, activity_mbq, patient_id)
            if changes["old_patient_id"] is not None:
                print(f"    PatientID:           {changes['old_patient_id']}  ->  {changes['new_patient_id']}")
            print(f"    PatientWeight:       {changes['old_weight']}  ->  {changes['new_weight']}")
            print(f"    RadionuclideTotalDose: {changes['old_dose']}  ->  {changes['new_dose']}")
        except Exception as e:
            print(f"    FEHLER: {e}")

    print(f"\nFertig. Aktualisierte Dateien gespeichert in: {output_dir}")
    print("Originaldateien im input-Ordner wurden nicht veraendert.")


if __name__ == "__main__":
    main()
