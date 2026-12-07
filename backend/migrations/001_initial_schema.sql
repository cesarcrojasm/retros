CREATE TABLE machines (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX machines_name_key ON machines (lower(name));

CREATE TABLE readings (
    id BIGSERIAL PRIMARY KEY,
    machine_id BIGINT NOT NULL REFERENCES machines(id) ON DELETE CASCADE,
    reading_date DATE NOT NULL,
    real_hours NUMERIC(10, 1) NOT NULL,
    billed_hours NUMERIC(10, 1) NOT NULL,
    image_path TEXT NOT NULL,
    detected_hours NUMERIC(10, 1),
    extraction_source TEXT NOT NULL CHECK (extraction_source IN ('vision_model', 'manual')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (machine_id, reading_date)
);

CREATE INDEX readings_machine_id_reading_date_idx
    ON readings (machine_id, reading_date DESC);
