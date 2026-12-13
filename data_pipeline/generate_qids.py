"""Extend the checked-in demo chart. Run before load_fhir.py to regenerate fixtures."""

import json
import random
from datetime import datetime, timedelta

from load_fhir import ITEM_DIR, RAW_DIR

SEED = 20251213
EHR = "https://example.org/fhir/qids-demo/ehr"
PORTAL = "https://example.org/fhir/qids-demo/patient-portal"
PATIENT = {"reference": "Patient/100001"}
CLINICIAN = {"reference": "Practitioner/100002"}


def later(timestamp, **delta):
    return (datetime.fromisoformat(timestamp) + timedelta(**delta)).isoformat().replace("+00:00", "Z")


def save(path, bundle):
    path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def generate():
    rng = random.Random(SEED)
    paths = {
        "Encounter": RAW_DIR / "Encounter.json",
        "Observation": RAW_DIR / "Observation.json",
        "QuestionnaireResponse": ITEM_DIR / "QuestionnaireResponse.json",
    }
    bundles = {kind: json.loads(path.read_bytes()) for kind, path in paths.items()}
    # Replace only this generator's entries, preserving the original service captures.
    for bundle in bundles.values():
        bundle["entry"] = [
            e for e in bundle["entry"]
            if e["resource"]["meta"].get("source") not in (EHR, PORTAL)
        ]

    def original(kind, rid):
        return next(e["resource"] for e in bundles[kind]["entry"] if e["resource"]["id"] == rid)

    def metadata(recorded, portal=False, version=1):
        return {
            "source": PORTAL if portal else EHR,
            "versionId": str(version),
            "lastUpdated": later(recorded, seconds=rng.randint(2, 90)),
            "tag": original("Encounter", 100009)["meta"]["tag"] + [
                {"system": "https://example.org/fhir/CodeSystem/qids-demo-source",
                 "code": "synthetic-follow-up"}
            ],
        }

    def add(resource):
        kind = resource["resourceType"]
        bundle = bundles[kind]
        base = bundle["link"][0]["url"].split("?")[0]
        bundle["entry"].append({
            "search": {"mode": "match"}, "resource": resource,
            "fullUrl": f"{base}/{resource['id']}",
        })

    def visit(rid, start, service="Outpatient psychiatry"):
        template = original("Encounter", 100009)
        end = later(start, minutes=40)
        add({
            "resourceType": "Encounter", "id": str(rid), "meta": metadata(end),
            "status": "finished", "class": template["class"], "type": [{"text": service}],
            "subject": PATIENT, "participant": [{"individual": CLINICIAN}],
            "period": {"start": start, "end": end},
        })

    def response(rid, form, authored, encounter=None, *, portal=False, status="completed"):
        template = original("QuestionnaireResponse", f"qids-demo-v10-{form}-form")
        respondent = PATIENT if form == "sr16" else CLINICIAN
        # Blank items are explicitly present. Omitted items have no item element.
        items = []
        for link, value in enumerate(answers[rid], 1):
            if value == "-":
                continue
            item = {"linkId": str(link)}
            if value != "?":
                item["answer"] = [{"valueInteger": int(value)}]
            items.append(item)
        record = {
            "resourceType": "QuestionnaireResponse", "id": str(rid),
            "meta": metadata(authored, portal), "questionnaire": template["questionnaire"],
            "status": status, "subject": PATIENT, "authored": authored,
            "source": respondent, "author": PATIENT if portal else CLINICIAN, "item": items,
        }
        if encounter:
            record["encounter"] = {"reference": f"Encounter/{encounter}"}
        add(record)
        return record

    def observation(rid, form, effective, value, encounter=None, *, derived=None,
                    issued=None, status="final", version=1, portal=False):
        template = original("Observation", 100016 if form == "sr16" else 100017)
        issued = issued or later(effective, minutes=rng.randint(2, 12))
        record = {
            "resourceType": "Observation", "id": str(rid), "meta": metadata(issued, portal, version),
            "status": status, "category": template["category"], "code": template["code"],
            "subject": PATIENT, "effectiveDateTime": effective, "issued": issued,
            "performer": template["performer"], "valueInteger": value,
        }
        if encounter:
            record["encounter"] = {"reference": f"Encounter/{encounter}"}
        if derived:
            record["derivedFrom"] = [{"reference": f"QuestionnaireResponse/{derived['id']}"}]
        return record

    visit(101001, "2025-06-09T15:00:00Z")
    visit(101002, "2025-07-07T14:00:00Z", "Psychotherapy")
    visit(101003, "2025-07-07T15:00:00Z")
    visit(101004, "2025-08-04T14:00:00Z")
    visit(101005, "2025-09-08T14:00:00Z")  # No assessment

    # One character per linkId (1..16). Hand-authored values keep the cases fixed.
    answers = {
        101101: "120011-1-1001200",
        101102: "110011-1-1001100",
        101103: "0100110101001101",
        101104: "120010-0-1001101",
        101105: "1100110101001200",
        101106: "12001?-?-1??????",
        101107: "0100100001001100",
        101108: "110010-0-1001201",
    }
    # Two separate self-reports on the same day, one from home and one in clinic.
    home = response(101101, "sr16", "2025-06-09T11:15:00Z", portal=True)
    add(observation(101201, "sr16", home["authored"], 8, derived=home, portal=True))
    repeat = response(101102, "sr16", "2025-06-09T15:06:00Z", 101001)
    add(observation(101202, "sr16", repeat["authored"], 6, 101001))  # No source link
    clinician = response(101103, "c16", "2025-06-09T15:28:00Z", 101001)
    add(observation(101203, "c16", clinician["authored"], 7, 101001, derived=clinician,
                    issued="2025-06-13T16:20:00Z"))

    # Between the two visits. The clinician's separate form has no total record.
    between = response(101104, "sr16", "2025-07-07T14:50:00Z")
    add(observation(101204, "sr16", between["authored"], 10, derived=between))
    response(101105, "c16", "2025-07-07T15:25:00Z", 101003)
    response(101106, "sr16", "2025-08-03T22:15:00Z", portal=True, status="in-progress")
    response(101107, "c16", "2025-08-04T14:08:00Z", 101004, status="entered-in-error")
    response(101108, "sr16", "2025-08-04T14:11:00Z", 101004)

    # The current search result and the archived prior representation share a logical ID.
    earlier = observation(101205, "c16", "2025-08-04T14:28:00Z", 12, 101004)
    add(observation(101205, "c16", earlier["effectiveDateTime"], 9, 101004,
                    status="amended", version=2, issued="2025-08-06T17:30:00Z"))
    add(observation(101206, "sr16", "2025-08-04T14:33:00Z", 17, 101004,
                    status="entered-in-error"))
    add(observation(101207, "sr16", "2025-12-22T19:10:00Z", 6, portal=True))

    for kind, bundle in bundles.items():
        bundle["total"] = len(bundle["entry"])
        save(paths[kind], bundle)
    save(RAW_DIR / "ObservationHistory.json", {
        "resourceType": "Bundle", "type": "collection", "entry": [{
            "fullUrl": bundles["Observation"]["entry"][0]["fullUrl"].rsplit("/", 1)[0] + "/101205",
            "resource": earlier,
        }],
    })


if __name__ == "__main__":
    generate()
