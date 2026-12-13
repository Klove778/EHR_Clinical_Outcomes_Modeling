# Raw QIDS FHIR R4 demo

The unpacked files in `raw/` are the ingestion inputs. The original ZIP files remain archival copies with the earlier identifiers. The chart has one patient (100001), one practitioner (100002), six appointments, one condition and ten finished behavioral health encounters. The original five visits and nine totals are unchanged. The baseline self-report and week-six totals come from a [teaching vignette](https://doi.org/10.12788/cp.0195). The other scores are fictional.

The loopback URLs belong to the original Medplum capture. The follow-ups are local synthetic additions. They use string FHIR IDs and the original local instrument codes. The loader retains the original numeric chart keys and the supplement's ID mapping. New visits have no appointment reference.

## Reproduce from the project root

```powershell
.\.venv\Scripts\python.exe data_pipeline/generate_qids.py
.\.venv\Scripts\python.exe data_pipeline/load_fhir.py
.\.venv\Scripts\python.exe data_pipeline/validate_qids.py
```

The generator uses seed 20251213 for issue and modification delays. Dates, item patterns and totals are fixed so the intended cases always occur. It replaces entries from the synthetic EHR and portal sources and writes the prior snapshot. The loader refreshes `lifestance_demo.raw_stg` transactionally using the root `.env`. Validation is read-only.

## Observation files

- `Observation.json` contains 16 current results. `code.coding` identifies the instrument, `valueInteger` holds the recorded total, and `performer` identifies the patient or practitioner. `derivedFrom[].reference` contains source references when supplied.
- `ObservationHistory.json` is a collection of earlier snapshots, separate from the current search results. Observation 101205 has an original final score of 12 (version 1) and an amended score of 9 (version 2). Both have the same clinical time.
- `effectiveDateTime` is the clinical time. `issued` is when this version became available. `meta.lastUpdated` is the resource modification time. The nine original results have no `issued` field. See [FHIR R4 Observation](https://hl7.org/fhir/R4/observation-definitions.html).

## Fixed examples

| Resource IDs | Source facts |
| --- | --- |
| 101201, 101202 | Separate self-reports on June 9. The portal total links to response 101101. The in-clinic total has no explicit link to response 101102. |
| 101203 | Clinician total linked to 101103, assessed June 9 and released June 13. |
| 101204 | Recorded total 10 references 101104, whose item pattern totals 7. Both are at 14:50 UTC between visits 101002 and 101003 without an encounter reference. |
| 101205, 101206 | Independent amended clinician result and a separate self-report marked entered-in-error. |
| 101207 | Standalone December portal total more than three months after the last encounter. |
| Encounter 101005 | Finished September visit without assessments. |

See the [item-level dataset](../QIDS_item_level_FHIR/README.md) for the questionnaire files.
