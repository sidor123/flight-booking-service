# ER Diagram

## Flight Service

```mermaid
erDiagram
    flights {
        UUID id PK "NOT NULL"
        VARCHAR(10) flight_number "NOT NULL"
        DATE departure_date "NOT NULL"
        VARCHAR(100) airline "NOT NULL"
        CHAR(3) origin "NOT NULL, IATA code e.g. SVO"
        CHAR(3) destination "NOT NULL, IATA code e.g. LED"
        TIMESTAMPTZ departure_time "NOT NULL"
        TIMESTAMPTZ arrival_time "NOT NULL"
        INT total_seats "NOT NULL, CHECK > 0"
        INT available_seats "NOT NULL, CHECK >= 0 AND <= total_seats"
        NUMERIC(10_2) price "NOT NULL, CHECK > 0"
        VARCHAR(20) status "NOT NULL, SCHEDULED|DEPARTED|CANCELLED|COMPLETED"
    }

    seat_reservations {
        UUID id PK "NOT NULL"
        UUID flight_id FK "NOT NULL, REFERENCES flights(id)"
        UUID booking_id FK "NOT NULL, UNIQUE, logical FK to bookings.id in Booking Service"
        INT seat_count "NOT NULL, CHECK > 0"
        VARCHAR(20) status "NOT NULL, ACTIVE|RELEASED|EXPIRED"
        TIMESTAMPTZ created_at "NOT NULL, DEFAULT NOW()"
        TIMESTAMPTZ updated_at "NOT NULL, DEFAULT NOW()"
    }

    flights ||--o{ seat_reservations : "has reservations"
```

---

## Booking Service

```mermaid
erDiagram
    bookings {
        UUID id PK "NOT NULL"
        UUID user_id "NOT NULL"
        UUID flight_id "NOT NULL, logical FK to flights.id in Flight Service"
        VARCHAR(255) passenger_name "NOT NULL"
        VARCHAR(255) passenger_email "NOT NULL"
        INT seat_count "NOT NULL, CHECK > 0"
        NUMERIC(10_2) total_price "NOT NULL, CHECK > 0, price snapshot at booking time"
        VARCHAR(20) status "NOT NULL, CONFIRMED|CANCELLED"
        TIMESTAMPTZ created_at "NOT NULL, DEFAULT NOW()"
        TIMESTAMPTZ updated_at "NOT NULL, DEFAULT NOW()"
    }
```
