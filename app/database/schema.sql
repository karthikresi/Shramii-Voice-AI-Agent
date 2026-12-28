CREATE TABLE IF NOT EXISTS customers (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  phone TEXT UNIQUE NOT NULL,
  do_not_call BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE TABLE IF NOT EXISTS technicians (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  skills TEXT[] NOT NULL DEFAULT '{}',
  available BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE IF NOT EXISTS visits (
  id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(id),
  technician_id TEXT REFERENCES technicians(id),
  start_time TIMESTAMPTZ,
  end_time TIMESTAMPTZ,
  status TEXT NOT NULL CHECK (status IN ('scheduled','confirmed','reschedule_requested','cancelled','no_answer','invalid_response','completed','human_review')),
  appliance TEXT,
  urgency TEXT NOT NULL DEFAULT 'normal',
  slot TEXT,
  UNIQUE (technician_id, start_time, end_time)
);
CREATE INDEX IF NOT EXISTS idx_visits_schedule ON visits (start_time, technician_id);
CREATE TABLE IF NOT EXISTS waiting_list (
  id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(id),
  appliance TEXT,
  preferred_slot TEXT,
  urgency TEXT NOT NULL DEFAULT 'normal',
  eligible BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE TABLE IF NOT EXISTS call_responses (
  id BIGSERIAL PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(id),
  status TEXT NOT NULL,
  response TEXT,
  transcript JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS technician_schedule (
  id BIGSERIAL PRIMARY KEY,
  technician_id TEXT NOT NULL REFERENCES technicians(id),
  visit_id TEXT NOT NULL REFERENCES visits(id),
  start_time TIMESTAMPTZ NOT NULL,
  end_time TIMESTAMPTZ NOT NULL,
  UNIQUE (technician_id, start_time)
);

-- Tomorrow's schedule, grouped and ordered by technician.
-- SELECT t.name AS technician, v.start_time, v.end_time, c.name AS customer
-- FROM visits v
-- JOIN technicians t ON t.id = v.technician_id
-- JOIN customers c ON c.id = v.customer_id
-- WHERE v.start_time >= %s AND v.start_time < %s
-- ORDER BY t.name, v.start_time;
