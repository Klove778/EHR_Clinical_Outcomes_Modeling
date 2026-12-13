CREATE SCHEMA IF NOT EXISTS raw_stg;
SET LOCAL search_path TO raw_stg;

CREATE TABLE IF NOT EXISTS patient (
    id integer PRIMARY KEY,
    name text,
    active boolean,
    version_id text,
    last_updated timestamptz
);

CREATE TABLE IF NOT EXISTS practitioner (
    id integer PRIMARY KEY,
    name text,
    active boolean,
    version_id text,
    last_updated timestamptz
);

CREATE TABLE IF NOT EXISTS appointment (
    id integer PRIMARY KEY,
    patient_id integer REFERENCES patient,
    practitioner_id integer REFERENCES practitioner,
    patient_status text,
    practitioner_status text,
    status text,
    start_time timestamptz,
    end_time timestamptz,
    cancellation_reason text,
    version_id text,
    last_updated timestamptz
);

CREATE TABLE IF NOT EXISTS encounter (
    id integer PRIMARY KEY,
    patient_id integer REFERENCES patient,
    practitioner_id integer REFERENCES practitioner,
    appointment_id integer REFERENCES appointment,
    condition_id integer,
    status text,
    class_system text,
    class_code text,
    class_display text,
    encounter_type text,
    start_time timestamptz,
    end_time timestamptz,
    version_id text,
    last_updated timestamptz
);

CREATE TABLE IF NOT EXISTS condition (
    id integer PRIMARY KEY,
    patient_id integer REFERENCES patient,
    encounter_id integer REFERENCES encounter,
    recorded_date date,
    condition_text text,
    clinical_status_system text,
    clinical_status_code text,
    clinical_status_display text,
    verification_status_system text,
    verification_status_code text,
    verification_status_display text,
    category_system text,
    category_code text,
    category_display text,
    version_id text,
    last_updated timestamptz
);

CREATE TABLE IF NOT EXISTS observation (
    id integer PRIMARY KEY,
    patient_id integer REFERENCES patient,
    encounter_id integer REFERENCES encounter,
    performer_patient_id integer REFERENCES patient,
    performer_practitioner_id integer REFERENCES practitioner,
    status text,
    effective_at timestamptz,
    value_integer integer,
    note text,
    observation_system text,
    observation_code text,
    observation_display text,
    category_system text,
    category_code text,
    category_display text,
    version_id text,
    last_updated timestamptz
);

-- Join tags using both the table name and the resource ID.
CREATE TABLE IF NOT EXISTS resource_tag (
    resource_type text,
    resource_id integer,
    tag_index integer,
    system text,
    code text,
    display text,
    PRIMARY KEY (resource_type, resource_id, tag_index)
);

CREATE TABLE IF NOT EXISTS questionnaire_item (
    questionnaire_id integer,
    link_id integer,
    questionnaire_url text NOT NULL,
    questionnaire_version text NOT NULL,
    title text,
    status text,
    experimental boolean,
    subject_type text,
    description text,
    item_text text NOT NULL,
    item_type text NOT NULL,
    answer_options integer[] NOT NULL,
    version_id text,
    last_updated timestamptz,
    PRIMARY KEY (questionnaire_id, link_id)
);

CREATE TABLE IF NOT EXISTS questionnaire_response_item (
    questionnaire_response_id integer,
    link_id integer,
    questionnaire_id integer NOT NULL,
    patient_id integer NOT NULL REFERENCES patient,
    encounter_id integer NOT NULL REFERENCES encounter,
    source_patient_id integer REFERENCES patient,
    source_practitioner_id integer REFERENCES practitioner,
    authored timestamptz NOT NULL,
    status text,
    answer_integer integer NOT NULL,
    version_id text,
    last_updated timestamptz,
    PRIMARY KEY (questionnaire_response_id, link_id),
    FOREIGN KEY (questionnaire_id, link_id) REFERENCES questionnaire_item,
    CHECK (num_nonnulls(source_patient_id, source_practitioner_id) = 1)
);

-- Additive upgrades also apply to an existing demo database.
ALTER TABLE observation
    ADD COLUMN IF NOT EXISTS issued_at timestamptz,
    ADD COLUMN IF NOT EXISTS derived_from text[],
    ADD COLUMN IF NOT EXISTS meta_source text,
    ADD COLUMN IF NOT EXISTS source_json jsonb;

-- Prior snapshots are a separate source from the current search results.
CREATE TABLE IF NOT EXISTS observation_history (
    LIKE observation,
    PRIMARY KEY (id, version_id)
);

ALTER TABLE resource_tag ADD COLUMN IF NOT EXISTS version_id text;
ALTER TABLE questionnaire_item ADD COLUMN IF NOT EXISTS resource_id text;
ALTER TABLE questionnaire_response_item
    ALTER COLUMN encounter_id DROP NOT NULL,
    ALTER COLUMN answer_integer DROP NOT NULL;

-- A response exists independently of how many items it contains.
CREATE TABLE IF NOT EXISTS questionnaire_response (
    id integer PRIMARY KEY,
    resource_id text NOT NULL,
    questionnaire_id integer NOT NULL,
    questionnaire text NOT NULL,
    patient_id integer NOT NULL REFERENCES patient,
    encounter_id integer REFERENCES encounter,
    source_patient_id integer REFERENCES patient,
    source_practitioner_id integer REFERENCES practitioner,
    author_patient_id integer REFERENCES patient,
    author_practitioner_id integer REFERENCES practitioner,
    authored timestamptz NOT NULL,
    status text NOT NULL,
    version_id text,
    last_updated timestamptz,
    meta_source text,
    source_json jsonb NOT NULL
);
