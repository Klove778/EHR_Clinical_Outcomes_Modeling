# EHR Clinical Outcomes Modeling

**Purpose:**

To familiarize myself with some of the complexities and common pitfalls of building data models for analysis on clinical assessments. 
  
**Simulated Request:**

“We would like to understand how closely patient-reported depression severity aligns with clinician-assessed depression severity. Please construct a longitudinal dataset comparing QIDS-SR and QIDS-C assessments for patients receiving behavioral health treatment, allowing us to examine discrepancies and how those discrepancies change over time.”

**Approach:**

I used Codex to source and load synthetic EHR data using FHIR standards. I prompted it to purposefully introduce commonly found wrinkles in EHR assessment data that I would have to account for. I used dbt to conduct the data modelling with a local Postgres SQL DB.  

Some of the challenges I worked through included:

  - Incomplete assessments
  - Combining assessments from disparate sources
  - Ensuring no duplicate assessments were present
  - Assessment scoring and pairing



**End Products:**

