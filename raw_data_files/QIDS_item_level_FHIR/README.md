# QIDS item-level responses

The two local definitions in `raw/Questionnaire.json` retain their original item numbers, labels, integer answer options and versions. The link from `QuestionnaireResponse.questionnaire` is the form's canonical URL plus version. The loader maps the self-report to 100024 and the clinician form to 100025.

`raw/QuestionnaireResponse.json` includes the six original simulated responses at weeks 10, 14 and 18 and eight generated follow-ups. The original six match their original Observation totals. The first three vignette totals have no item responses. The new records include deliberate discrepancies. The original ZIP file is unchanged.

- `subject` identifies the patient. `source` identifies the respondent and `author` identifies who recorded the responses when supplied. `meta.source` distinguishes the synthetic patient portal and EHR. `encounter` is optional.
- `authored` records when answers were last changed. `meta.lastUpdated` describes the resource version. See [FHIR R4 QuestionnaireResponse](https://hl7.org/fhir/R4/questionnaireresponse-definitions.html).
- `item[].linkId` identifies the item and `answer[].valueInteger` holds its value. A recorded zero is distinct from an item without an answer. Omitted alternate appetite and weight directions do not create item rows.
- Response 101105 is completed with no corresponding Observation. Response 101106 is in progress with six answers and eight explicit blanks. Response 101107 is entered-in-error. Response 101108 is a completed self-report during encounter 101004.

The original supplement uses legacy string identifiers. The loader keeps those identifiers in `resource_id` alongside the existing integer keys. Response headers and current and archived Observations retain complete source resources in `source_json`.

See the [chart README](../QIDS_raw_FHIR_responses/README.md) for reproduction commands and the remaining examples.
