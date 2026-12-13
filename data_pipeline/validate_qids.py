"""Read-only checks for the checked-in QIDS example after load_fhir.py."""

from datetime import datetime, timedelta

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

from load_fhir import ITEM_DIR, PIPELINE, RAW_DIR, integer_id, read_resources


def validate(conn):
    conn.execute("SET TRANSACTION READ ONLY")
    conn.execute("SET LOCAL search_path TO raw_stg")
    encounters = {r["id"]: r for r in conn.execute("SELECT * FROM encounter")}
    current = {r["id"]: r for r in conn.execute("SELECT * FROM observation")}
    history = list(conn.execute("SELECT * FROM observation_history"))
    forms = {r["id"]: r for r in conn.execute("SELECT * FROM questionnaire_response")}
    items = {(r["questionnaire_response_id"], r["link_id"]): r["answer_integer"]
             for r in conn.execute("SELECT * FROM questionnaire_response_item")}

    def reference(resource, key):
        if key in resource:
            return integer_id(resource[key]["reference"].split("/")[1])
        return None

    for rows, path in [
        (current.values(), RAW_DIR / "Observation.json"),
        (history, RAW_DIR / "ObservationHistory.json"),
        (forms.values(), ITEM_DIR / "QuestionnaireResponse.json"),
    ]:
        resources = read_resources(path)
        assert len(rows) == len(resources), path
        indexed = {(r["id"], r["version_id"]): r for r in rows}
        for resource in resources:
            meta = resource["meta"]
            row = indexed[integer_id(resource["id"]), meta["versionId"]]
            assert row["source_json"] == resource
            assert row["last_updated"] == datetime.fromisoformat(meta["lastUpdated"])
            assert row["meta_source"] == meta.get("source")
            assert row["status"] == resource["status"]
            assert row["encounter_id"] == reference(resource, "encounter")
            assert row["patient_id"] == reference(resource, "subject")
            if resource["resourceType"] == "Observation":
                assert row["value_integer"] == resource["valueInteger"]
                assert row["observation_code"] == resource["code"]["coding"][0]["code"]
                assert row["effective_at"] == datetime.fromisoformat(resource["effectiveDateTime"])
                issued = datetime.fromisoformat(resource["issued"]) if "issued" in resource else None
                assert row["issued_at"] == issued
                assert row["derived_from"] == ([r["reference"] for r in resource["derivedFrom"]]
                                               if "derivedFrom" in resource else None)
                for ref in row["derived_from"] or []:
                    assert ref in {"QuestionnaireResponse/" + f["resource_id"] for f in forms.values()}
            else:
                assert row["resource_id"] == resource["id"]
                assert row["questionnaire"] == resource["questionnaire"]
                assert row["authored"] == datetime.fromisoformat(resource["authored"])
                for role in ("source", "author"):
                    for actor in ("Patient", "Practitioner"):
                        ref = resource.get(role, {}).get("reference", "")
                        expected = reference(resource, role) if ref.startswith(actor + "/") else None
                        assert row[f"{role}_{actor.lower()}_id"] == expected

    expected_items = {
        (integer_id(q["id"]), int(item["linkId"])): item["answer"][0]["valueInteger"]
        if item.get("answer") else None
        for q in read_resources(ITEM_DIR / "QuestionnaireResponse.json")
        for item in q.get("item", [])
    }
    assert items == expected_items
    print(f"Verified {len(current)} current scores, {len(history)} previous versions, "
          f"{len(forms)} responses and {len(items)} items against JSON.")

    # Known fixture cases only. No linkage decisions or scores are computed here.
    visit = encounters[101001]
    morning, repeat = forms[101101], forms[101102]
    assert morning["meta_source"].endswith("/patient-portal") and morning["encounter_id"] is None
    assert morning["patient_id"] == repeat["patient_id"] == visit["patient_id"]
    assert morning["questionnaire_id"] == repeat["questionnaire_id"] == 100024
    assert morning["authored"].date() == repeat["authored"].date()
    assert morning["authored"] < visit["start_time"] < repeat["authored"] < visit["end_time"]
    assert current[101201]["derived_from"] == ["QuestionnaireResponse/101101"]
    assert current[101202]["derived_from"] is None and current[101202]["effective_at"] == repeat["authored"]
    assert current[101203]["issued_at"] - visit["end_time"] > timedelta(days=3)
    assert current[101204]["derived_from"] == ["QuestionnaireResponse/101104"]
    assert current[101204]["value_integer"] == 10
    assert forms[101104]["encounter_id"] is None and current[101204]["encounter_id"] is None
    assert encounters[101002]["end_time"] < forms[101104]["authored"] < encounters[101003]["start_time"]
    assert forms[101105]["status"] == "completed" and forms[101105]["encounter_id"] == 101003
    assert all(r["encounter_id"] != 101003 for r in current.values())
    assert forms[101106]["status"] == "in-progress" and items[101106, 5] == 1
    assert items[101106, 6] is None and (101106, 7) not in items and items[101106, 4] == 0
    assert forms[101107]["status"] == current[101206]["status"] == "entered-in-error"
    assert (history[0]["id"], history[0]["status"], history[0]["value_integer"]) == (101205, "final", 12)
    assert (current[101205]["status"], current[101205]["value_integer"]) == ("amended", 9)
    assert history[0]["effective_at"] == current[101205]["effective_at"]
    assert history[0]["issued_at"] < current[101205]["issued_at"]
    assert encounters[101005]["status"] == "finished"
    assert all(r["encounter_id"] != 101005 for r in [*current.values(), *history, *forms.values()])
    assert current[101207]["encounter_id"] is None
    assert current[101207]["effective_at"] - max(e["end_time"] for e in encounters.values()) > timedelta(days=90)
    print("Fixture scenario checks passed.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run validation without Python optimization so assertions are enabled.")
    load_dotenv(PIPELINE.parent / ".env")
    with psycopg.connect(row_factory=dict_row) as connection:
        validate(connection)
