import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from test_firebase import db

BACKUP_FILE = Path(__file__).resolve().parent / "database_backup_utf8.json"
MAX_BATCH_SIZE = 500


def sanitize_doc_id(raw_id: Any) -> str:
    """Convert a Django primary key into a valid Firestore document ID."""
    doc_id = str(raw_id).strip().replace("/", "_")
    return doc_id if doc_id and doc_id not in (".", "..") else hashlib.sha256(str(raw_id).encode("utf-8")).hexdigest()


def build_doc_id(record: dict[str, Any]) -> str:
    """Use Django PK as Firestore document ID, with deterministic fallback for natural-key records."""
    pk = record.get("pk")
    if pk is not None and str(pk).strip() != "":
        return sanitize_doc_id(pk)

    fields_json = json.dumps(record.get("fields", {}), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(fields_json.encode("utf-8")).hexdigest()[:24]


def load_backup_records(backup_path: Path) -> list[dict[str, Any]]:
    """Read and strictly validate UTF-8 JSON records from database_backup_utf8.json."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    try:
        with backup_path.open("r", encoding="utf-8", errors="strict") as f:
            data = json.load(f)
    except UnicodeDecodeError as exc:
        raise UnicodeDecodeError(
            exc.encoding,
            exc.object,
            exc.start,
            exc.end,
            (
                f"{exc.reason}. '{backup_path.name}' is not valid UTF-8. "
                "Regenerate it as UTF-8 using: "
                "python manage.py dumpdata --natural-foreign --natural-primary --indent 2 --output database_backup_utf8.json"
            ),
        ) from exc

    if not isinstance(data, list):
        raise ValueError("Expected database_backup_utf8.json to contain a JSON list of records.")

    return data


def upload_to_firestore(backup_path: Path = BACKUP_FILE) -> None:
    """Upload Django backup records into separate Firestore collections in batches of up to 500."""
    try:
        records = load_backup_records(backup_path)
    except Exception as exc:
        print(f"[ERROR] Failed to load backup file: {exc}")
        return

    if not records:
        print("No records found in database_backup_utf8.json. Nothing to upload.")
        return

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        if not isinstance(record, dict) or "model" not in record:
            continue
        collection_name = str(record["model"]).replace(".", "_")
        grouped[collection_name].append(record)

    total_records = sum(len(items) for items in grouped.values())
    print(f"Found {total_records} records across {len(grouped)} Django models.")

    uploaded_count = 0
    failed_batches = 0

    for collection_name, model_records in grouped.items():
        model_total = len(model_records)
        print(f"\nUploading collection '{collection_name}' ({model_total} documents)...")

        for start in range(0, model_total, MAX_BATCH_SIZE):
            chunk = model_records[start : start + MAX_BATCH_SIZE]
            batch = db.batch()

            for record in chunk:
                doc_id = build_doc_id(record)
                doc_ref = db.collection(collection_name).document(doc_id)
                payload = {
                    "model": record.get("model"),
                    "pk": record.get("pk"),
                    "fields": record.get("fields", {}),
                }
                batch.set(doc_ref, payload, merge=True)

            try:
                batch.commit()
                uploaded_count += len(chunk)
                end = start + len(chunk)
                print(
                    f"  [OK] {collection_name}: uploaded {end}/{model_total} "
                    f"(overall {uploaded_count}/{total_records})"
                )
            except Exception as exc:
                failed_batches += 1
                print(
                    f"  [ERROR] Failed batch {start + 1}-{start + len(chunk)} "
                    f"for '{collection_name}': {exc}"
                )

    print("\n--- Firestore Upload Summary ---")
    print(f"Total uploaded: {uploaded_count}/{total_records}")
    if failed_batches:
        print(f"Failed batches: {failed_batches}")
    else:
        print("All records uploaded successfully to Firestore!")


if __name__ == "__main__":
    upload_to_firestore()
