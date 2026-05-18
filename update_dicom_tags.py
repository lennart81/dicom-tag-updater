"""
DICOM Tag Updater
Aktualisiert DICOM-Tags (PatientWeight, RadionuclideTotalDose, PatientID) im input-Ordner.
Unterstuetzt SPECT, PET und CT.
"""

import os
import pydicom


_DICOM_MAGIC_OFFSET = 128
_DICOM_MAGIC = b"DICM"


def _is_dicom(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            f.seek(_DICOM_MAGIC_OFFSET)
            return f.read(4) == _DICOM_MAGIC
    except OSError:
        return False


def find_dicom_files(input_dir: str) -> list[tuple[str, str]]:
    """Findet alle DICOM-Dateien rekursiv (.dcm oder DICOM Magic Bytes)."""
    results = []
    for root, _, files in os.walk(input_dir):
        for filename in files:
            abs_path = os.path.join(root, filename)
            if filename.lower().endswith(".dcm") or _is_dicom(abs_path):
                rel_path = os.path.relpath(abs_path, input_dir)
                results.append((abs_path, rel_path))
    return results


def get_mode() -> int:
    print("\nModus:")
    print("  [1] Alle Tags aktualisieren (Gewicht, Aktivitaet, Patient ID optional)")
    print("  [2] Nur Patient ID aktualisieren (alle Modalitaeten: SPECT/PET/CT)")
    while True:
        choice = input("Auswahl (1/2): ").strip()
        if choice in ("1", "2"):
            return int(choice)
        print("  Bitte 1 oder 2 eingeben.")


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
    value = input("\nNeue Patient ID (leer lassen zum Ueberspringen): ").strip()
    return value if value else None


def get_required_patient_id() -> str:
    while True:
        value = input("\nNeue Patient ID: ").strip()
        if value:
            return value
        print("  Patient ID darf nicht leer sein.")


def update_all_tags(
    src_path: str,
    dst_path: str,
    weight_kg: float,
    activity_mbq: float,
    patient_id: str | None = None,
) -> dict:
    ds = pydicom.dcmread(src_path)

    old_patient_id = None
    if patient_id is not None:
        old_patient_id = str(ds.get("PatientID", "nicht vorhanden"))
        ds.PatientID = patient_id

    old_weight = str(ds.get("PatientWeight", "nicht vorhanden"))
    ds.PatientWeight = f"{weight_kg:.3f}"

    activity_bq = activity_mbq * 1_000_000.0
    old_dose = "nicht vorhanden"

    rp_seq_tag = pydicom.tag.Tag(0x0054, 0x0016)
    if rp_seq_tag in ds:
        rp_seq = ds[rp_seq_tag].value
        if len(rp_seq) > 0:
            item = rp_seq[0]
            old_dose = str(item.get("RadionuclideTotalDose", "nicht vorhanden"))
            item.RadionuclideTotalDose = f"{activity_bq:.1f}"
    else:
        print(f"  WARNUNG: RadiopharmaceuticalInformationSequence nicht gefunden in {os.path.basename(src_path)}")

    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    ds.save_as(dst_path)

    return {
        "old_patient_id": old_patient_id,
        "new_patient_id": patient_id,
        "old_weight": old_weight,
        "new_weight": f"{weight_kg:.3f} kg",
        "old_dose": old_dose,
        "new_dose": f"{activity_bq:.1f} Bq ({activity_mbq} MBq)",
    }


def update_patient_id_only(src_path: str, dst_path: str, patient_id: str) -> dict:
    ds = pydicom.dcmread(src_path)
    old_patient_id = str(ds.get("PatientID", "nicht vorhanden"))
    ds.PatientID = patient_id
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    ds.save_as(dst_path)
    return {"old_patient_id": old_patient_id, "new_patient_id": patient_id}


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    input_dir = os.path.join(script_dir, "input")
    output_dir = os.path.join(script_dir, "output")

    if not os.path.isdir(input_dir):
        print(f"Fehler: input-Ordner nicht gefunden: {input_dir}")
        return

    print("=" * 60)
    print("  DICOM Tag Updater")
    print("=" * 60)

    mode = get_mode()

    if mode == 1:
        weight_kg = get_float_input("\nKoerpergewicht (kg): ")
        activity_mbq = get_float_input("Injizierte Aktivitaet (MBq): ")
        patient_id = get_optional_patient_id()
    else:
        patient_id = get_required_patient_id()

    dicom_files = find_dicom_files(input_dir)
    if not dicom_files:
        print("\nKeine DICOM-Dateien im input-Ordner gefunden.")
        return

    print(f"\n{len(dicom_files)} DICOM-Datei(en) gefunden. Starte Verarbeitung...\n")

    for abs_path, rel_path in dicom_files:
        dst_path = os.path.join(output_dir, rel_path)
        print(f"  Verarbeite: {rel_path}")
        try:
            if mode == 1:
                changes = update_all_tags(abs_path, dst_path, weight_kg, activity_mbq, patient_id)
                if changes["old_patient_id"] is not None:
                    print(f"    PatientID:             {changes['old_patient_id']}  ->  {changes['new_patient_id']}")
                print(f"    PatientWeight:         {changes['old_weight']}  ->  {changes['new_weight']}")
                print(f"    RadionuclideTotalDose: {changes['old_dose']}  ->  {changes['new_dose']}")
            else:
                changes = update_patient_id_only(abs_path, dst_path, patient_id)
                print(f"    PatientID:             {changes['old_patient_id']}  ->  {changes['new_patient_id']}")
        except Exception as e:
            print(f"    FEHLER: {e}")

    print(f"\nFertig. Aktualisierte Dateien gespeichert in: {output_dir}")
    print("Originaldateien im input-Ordner wurden nicht veraendert.")


if __name__ == "__main__":
    main()
