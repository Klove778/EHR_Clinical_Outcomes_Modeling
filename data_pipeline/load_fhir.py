"""Refresh the QIDS source tables and their metadata tags in one transaction."""

import json
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql
from psycopg.types.json import Jsonb

PIPELINE = Path(__file__).resolve().parent
DATA_DIR = PIPELINE.parent / "raw_data_files"
RAW_DIR = DATA_DIR / "QIDS_raw_FHIR_responses" / "raw"
ITEM_DIR = DATA_DIR / "QIDS_item_level_FHIR" / "raw"

# The supplement still uses the original chart IDs. Keep the mapping stable
# even if the order of resources in either bundle changes.
SUPPLEMENT_IDS = {
    "qids-demo-patient": 100001,
    "qids-demo-clinician": 100002,
    "qids-demo-v10": 100011,
    "qids-demo-v14": 100012,
    "qids-demo-v18": 100013,
    "qids-demo-sr16": 100024,
    "qids-demo-c16": 100025,
    "qids-demo-v10-sr16-form": 100026,
    "qids-demo-v10-c16-form": 100027,
    "qids-demo-v14-sr16-form": 100028,
    "qids-demo-v14-c16-form": 100029,
    "qids-demo-v18-sr16-form": 100030,
    "qids-demo-v18-c16-form": 100031,
}


def integer_id(value):
    if value in SUPPLEMENT_IDS:
        return SUPPLEMENT_IDS[value]
    return int(value)


def read_resources(path):
    data = json.loads(path.read_bytes())
    if data["resourceType"] == "Bundle":
        return [entry["resource"] for entry in data.get("entry", [])]
    return [data]


def single(items):
    """Avoid silently discarding additional values in a single-valued column."""
    if len(items) > 1:
        raise ValueError("Multiple values found for a single column. Check the source mapping.")
    return items[0] if items else {}


def reference_id(reference, expected_type):
    if not reference:
        return None
    kind, resource_id = reference["reference"].split("/")
    if kind != expected_type:
        raise ValueError(f"Expected a {expected_type} reference, got {kind}")
    return integer_id(resource_id)


def coding(prefix, code):
    return {
        f"{prefix}_system": code.get("system"),
        f"{prefix}_code": code.get("code"),
        f"{prefix}_display": code.get("display"),
    }


def person(r):
    return {"name": single(r.get("name", [])).get("text"), "active": r.get("active")}


def appointment(r):
    row = {
        "status": r["status"],
        "start_time": r.get("start"),
        "end_time": r.get("end"),
        "cancellation_reason": r.get("cancelationReason", {}).get("text"),
    }
    for participant in r["participant"]:
        kind, actor_id = participant["actor"]["reference"].split("/")
        role = {"Patient": "patient", "Practitioner": "practitioner"}[kind]
        if f"{role}_id" in row:
            raise ValueError(f"Multiple {role} participants in one appointment")
        row[f"{role}_id"] = int(actor_id)
        row[f"{role}_status"] = participant["status"]
    return row


def encounter(r):
    participant = single(r.get("participant", []))
    diagnosis = single(r.get("diagnosis", []))
    period = r.get("period", {})
    return {
        "patient_id": reference_id(r["subject"], "Patient"),
        "practitioner_id": reference_id(participant.get("individual"), "Practitioner"),
        "appointment_id": reference_id(single(r.get("appointment", [])), "Appointment"),
        "condition_id": reference_id(diagnosis.get("condition"), "Condition"),
        "status": r["status"],
        **coding("class", r["class"]),
        "encounter_type": single(r.get("type", [])).get("text"),
        "start_time": period.get("start"),
        "end_time": period.get("end"),
    }


def condition(r):
    category = single(r.get("category", []))
    return {
        "patient_id": reference_id(r["subject"], "Patient"),
        "encounter_id": reference_id(r.get("encounter"), "Encounter"),
        "recorded_date": r.get("recordedDate"),
        "condition_text": r["code"].get("text"),
        **coding("clinical_status", single(r["clinicalStatus"]["coding"])),
        **coding("verification_status", single(r["verificationStatus"]["coding"])),
        **coding("category", single(category.get("coding", []))),
    }


def observation(r):
    category = single(r.get("category", []))
    row = {
        "patient_id": reference_id(r["subject"], "Patient"),
        "encounter_id": reference_id(r.get("encounter"), "Encounter"),
        "status": r["status"],
        "effective_at": r.get("effectiveDateTime"),
        "issued_at": r.get("issued"),
        "derived_from": [ref["reference"] for ref in r["derivedFrom"]] if "derivedFrom" in r else None,
        "meta_source": r.get("meta", {}).get("source"),
        "source_json": Jsonb(r),
        "value_integer": r.get("valueInteger"),
        "note": single(r.get("note", [])).get("text"),
        **coding("observation", single(r["code"]["coding"])),
        **coding("category", single(category.get("coding", []))),
    }
    performer = single(r.get("performer", []))
    if performer:
        kind, performer_id = performer["reference"].split("/")
        column = {"Patient": "performer_patient_id", "Practitioner": "performer_practitioner_id"}
        row[column[kind]] = int(performer_id)
    return row


# Load referenced tables before the records that depend on them.
MAPPINGS = {
    "Patient": person,
    "Practitioner": person,
    "Appointment": appointment,
    "Encounter": encounter,
    "Condition": condition,
    "Observation": observation,
    "ObservationHistory": observation,
}


def insert(conn, table, row):
    statement = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, row)),
        sql.SQL(", ").join(sql.Placeholder() for _ in row),
    )
    conn.execute(statement, tuple(row.values()))


def metadata(conn, kind, resource):
    meta = resource.get("meta", {})
    for index, tag in enumerate(meta.get("tag", [])):
        insert(conn, "resource_tag", {
            "resource_type": kind,
            "resource_id": integer_id(resource["id"]),
            "version_id": meta["versionId"],
            "tag_index": index,
            "system": tag.get("system"),
            "code": tag.get("code"),
            "display": tag.get("display"),
        })
    return {"version_id": meta.get("versionId"), "last_updated": meta.get("lastUpdated")}


def load_questionnaires(conn):
    # Responses identify the exact form by its canonical URL and version.
    forms = {}
    for form in read_resources(ITEM_DIR / "Questionnaire.json"):
        form_id = integer_id(form["id"])
        canonical = f"{form['url']}|{form['version']}"
        if canonical in forms:
            raise ValueError(f"Duplicate questionnaire: {canonical}")
        forms[canonical] = form_id
        header = {
            "questionnaire_id": form_id,
            "resource_id": form["id"],
            "questionnaire_url": form["url"],
            "questionnaire_version": form["version"],
            "title": form["title"],
            "status": form["status"],
            "experimental": form.get("experimental"),
            "subject_type": single(form["subjectType"]),
            "description": form.get("description"),
            **metadata(conn, "questionnaire", form),
        }
        for item in form["item"]:
            insert(conn, "questionnaire_item", {
                **header,
                "link_id": int(item["linkId"]),
                "item_text": item["text"],
                "item_type": item["type"],
                "answer_options": [option["valueInteger"] for option in item["answerOption"]],
            })

    for response in read_resources(ITEM_DIR / "QuestionnaireResponse.json"):
        source_type, source_id = response["source"]["reference"].split("/")
        source_column = {"Patient": "source_patient_id", "Practitioner": "source_practitioner_id"}
        header = {
            "questionnaire_response_id": integer_id(response["id"]),
            "questionnaire_id": forms[response["questionnaire"]],
            "patient_id": reference_id(response["subject"], "Patient"),
            "encounter_id": reference_id(response.get("encounter"), "Encounter"),
            source_column[source_type]: integer_id(source_id),
            "authored": response["authored"],
            "status": response["status"],
            **metadata(conn, "questionnaire_response", response),
        }
        response_row = header.copy()
        response_row["id"] = response_row.pop("questionnaire_response_id")
        if "author" in response:
            kind, author_id = response["author"]["reference"].split("/")
            author_column = {"Patient": "author_patient_id", "Practitioner": "author_practitioner_id"}
            response_row[author_column[kind]] = integer_id(author_id)
        insert(conn, "questionnaire_response", {
            **response_row,
            "resource_id": response["id"],
            "questionnaire": response["questionnaire"],
            "meta_source": response.get("meta", {}).get("source"),
            "source_json": Jsonb(response),
        })
        for item in response.get("item", []):
            insert(conn, "questionnaire_response_item", {
                **header,
                "link_id": int(item["linkId"]),
                "answer_integer": single(item["answer"])["valueInteger"] if item.get("answer") else None,
            })

    for table in ("questionnaire_item", "questionnaire_response", "questionnaire_response_item"):
        count = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))).fetchone()[0]
        print(f"{table} ({count} rows)")


def refresh(conn):
    if conn.info.dbname != "lifestance_demo":
        raise ValueError("Set PGDATABASE=lifestance_demo before refreshing source tables.")

    files = {path.stem: path for path in RAW_DIR.glob("*.json")}
    unexpected = files.keys() ^ MAPPINGS.keys()
    if unexpected:
        raise ValueError(f"Check missing or unmapped JSON files: {sorted(unexpected)}")

    conn.execute((PIPELINE / "schema.sql").read_text())
    conn.execute("""
        TRUNCATE patient, practitioner, appointment, encounter, condition, observation, observation_history,
                 resource_tag, questionnaire_item, questionnaire_response, questionnaire_response_item
    """)

    for kind, mapping in MAPPINGS.items():
        resources = read_resources(files[kind])
        table = "observation_history" if kind == "ObservationHistory" else kind.lower()
        resource_type = "Observation" if kind == "ObservationHistory" else kind
        for resource in resources:
            if resource["resourceType"] != resource_type:
                raise ValueError(f"Unexpected resource type in {files[kind].name}")
            insert(conn, table, {
                "id": resource["id"],
                **metadata(conn, table, resource),
                **mapping(resource),
            })
        print(f"{kind}.json -> {table} ({len(resources)} rows)")

    load_questionnaires(conn)


if __name__ == "__main__":
    load_dotenv(PIPELINE.parent / ".env")
    with psycopg.connect() as connection:
        refresh(connection)
    print("Refresh complete.")
