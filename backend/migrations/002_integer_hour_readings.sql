ALTER TABLE retros.readings
    ALTER COLUMN real_hours TYPE NUMERIC(10, 0) USING ROUND(real_hours),
    ALTER COLUMN billed_hours TYPE NUMERIC(10, 0) USING ROUND(billed_hours);
