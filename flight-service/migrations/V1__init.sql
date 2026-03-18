CREATE TABLE IF NOT EXISTS flights (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    flight_number   VARCHAR(10)     NOT NULL,
    departure_date  DATE            NOT NULL,
    airline         VARCHAR(100)    NOT NULL,
    origin          CHAR(3)         NOT NULL,
    destination     CHAR(3)         NOT NULL,
    departure_time  TIMESTAMPTZ     NOT NULL,
    arrival_time    TIMESTAMPTZ     NOT NULL,
    total_seats     INT             NOT NULL CHECK (total_seats > 0),
    available_seats INT             NOT NULL CHECK (available_seats >= 0),
    price           NUMERIC(10, 2)  NOT NULL CHECK (price > 0),
    status          VARCHAR(20)     NOT NULL DEFAULT 'SCHEDULED'
                        CHECK (status IN ('SCHEDULED', 'DEPARTED', 'CANCELLED', 'COMPLETED')),
    CONSTRAINT uq_flight_number_date UNIQUE (flight_number, departure_date),
    CONSTRAINT chk_available_lte_total CHECK (available_seats <= total_seats)
);

CREATE TABLE IF NOT EXISTS seat_reservations (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    flight_id   UUID            NOT NULL REFERENCES flights(id),
    booking_id  UUID            NOT NULL,
    seat_count  INT             NOT NULL CHECK (seat_count > 0),
    status      VARCHAR(20)     NOT NULL DEFAULT 'ACTIVE'
                    CHECK (status IN ('ACTIVE', 'RELEASED', 'EXPIRED')),
    created_at  TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_booking_reservation UNIQUE (booking_id)
);

CREATE INDEX IF NOT EXISTS idx_flights_origin_dest ON flights (origin, destination);
CREATE INDEX IF NOT EXISTS idx_flights_departure_date ON flights (departure_date);
CREATE INDEX IF NOT EXISTS idx_seat_reservations_booking ON seat_reservations (booking_id);
CREATE INDEX IF NOT EXISTS idx_seat_reservations_flight ON seat_reservations (flight_id);

INSERT INTO flights (flight_number, departure_date, airline, origin, destination,
                     departure_time, arrival_time, total_seats, available_seats, price, status)
VALUES
    ('SU1234', '2026-04-01', 'Aeroflot', 'SVO', 'LED',
     '2026-04-01 08:00:00+03', '2026-04-01 09:30:00+03',
     150, 150, 3500.00, 'SCHEDULED'),
    ('SU5678', '2026-04-01', 'Aeroflot', 'SVO', 'AER',
     '2026-04-01 10:00:00+03', '2026-04-01 13:00:00+03',
     180, 180, 5200.00, 'SCHEDULED'),
    ('U6100',  '2026-04-02', 'Ural Airlines', 'VKO', 'LED',
     '2026-04-02 07:30:00+03', '2026-04-02 09:00:00+03',
     120, 120, 2800.00, 'SCHEDULED'),
    ('S7200',  '2026-04-02', 'S7 Airlines', 'DME', 'OVB',
     '2026-04-02 14:00:00+03', '2026-04-02 19:30:00+03',
     200, 200, 7100.00, 'SCHEDULED')
ON CONFLICT DO NOTHING;
