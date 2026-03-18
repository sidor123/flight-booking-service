import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

import grpc
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.db import get_connection
from app import grpc_client

logger = logging.getLogger(__name__)

router = APIRouter()


class CreateBookingRequest(BaseModel):
    user_id: str
    flight_id: str
    passenger_name: str
    passenger_email: str
    seat_count: int


def _grpc_error_to_http(exc: grpc.RpcError):
    code = exc.code()
    detail = exc.details()
    if code == grpc.StatusCode.NOT_FOUND:
        raise HTTPException(status_code=404, detail=detail)
    if code == grpc.StatusCode.RESOURCE_EXHAUSTED:
        raise HTTPException(status_code=409, detail=detail)
    if code == grpc.StatusCode.INVALID_ARGUMENT:
        raise HTTPException(status_code=400, detail=detail)
    if code == grpc.StatusCode.UNAUTHENTICATED:
        raise HTTPException(status_code=401, detail=detail)
    raise HTTPException(status_code=502, detail=f"Flight Service error: {detail}")


_FLIGHT_STATUS_NAMES = {0: "SCHEDULED", 1: "DEPARTED", 2: "CANCELLED", 3: "COMPLETED"}


def _flight_to_dict(flight) -> dict:
    return {
        "id": flight.id,
        "flight_number": flight.flight_number,
        "airline": flight.airline,
        "origin": flight.origin,
        "destination": flight.destination,
        "departure_time": flight.departure_time.ToDatetime().isoformat(),
        "arrival_time": flight.arrival_time.ToDatetime().isoformat(),
        "total_seats": flight.total_seats,
        "available_seats": flight.available_seats,
        "price": flight.price,
        "status": _FLIGHT_STATUS_NAMES.get(flight.status, "SCHEDULED"),
    }


def _booking_row_to_dict(row) -> dict:
    return {
        "id": str(row["id"]),
        "user_id": str(row["user_id"]),
        "flight_id": str(row["flight_id"]),
        "passenger_name": row["passenger_name"],
        "passenger_email": row["passenger_email"],
        "seat_count": row["seat_count"],
        "total_price": float(row["total_price"]),
        "status": row["status"],
        "created_at": row["created_at"].isoformat(),
        "updated_at": row["updated_at"].isoformat(),
    }


@router.get("/flights")
def search_flights(
    origin: str = Query(..., description="IATA origin code"),
    destination: str = Query(..., description="IATA destination code"),
    date: Optional[str] = Query(None, description="Date in YYYY-MM-DD format"),
):
    try:
        flights = grpc_client.search_flights(origin, destination, date or "")
    except grpc.RpcError as exc:
        _grpc_error_to_http(exc)
    return {"flights": [_flight_to_dict(f) for f in flights]}


@router.get("/flights/{flight_id}")
def get_flight(flight_id: str):
    try:
        flight = grpc_client.get_flight(flight_id)
    except grpc.RpcError as exc:
        _grpc_error_to_http(exc)
    return _flight_to_dict(flight)


@router.post("/bookings", status_code=201)
def create_booking(body: CreateBookingRequest):
    if body.seat_count <= 0:
        raise HTTPException(status_code=400, detail="seat_count must be > 0")

    try:
        flight = grpc_client.get_flight(body.flight_id)
    except grpc.RpcError as exc:
        _grpc_error_to_http(exc)

    booking_id = str(uuid.uuid4())
    try:
        grpc_client.reserve_seats(body.flight_id, body.seat_count, booking_id)
    except grpc.RpcError as exc:
        _grpc_error_to_http(exc)

    total_price = body.seat_count * flight.price

    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO bookings
                        (id, user_id, flight_id, passenger_name, passenger_email,
                         seat_count, total_price, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'CONFIRMED')
                    RETURNING *
                    """,
                    (
                        booking_id,
                        body.user_id,
                        body.flight_id,
                        body.passenger_name,
                        body.passenger_email,
                        body.seat_count,
                        total_price,
                    ),
                )
                row = cur.fetchone()
    finally:
        conn.close()

    logger.info("Booking %s created for flight %s", booking_id, body.flight_id)
    return _booking_row_to_dict(row)


@router.get("/bookings/{booking_id}")
def get_booking(booking_id: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Booking {booking_id} not found")
    return _booking_row_to_dict(row)


@router.post("/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    if row is None:
        raise HTTPException(status_code=404, detail=f"Booking {booking_id} not found")
    if row["status"] != "CONFIRMED":
        raise HTTPException(status_code=409, detail="Booking is not in CONFIRMED status")

    try:
        grpc_client.release_reservation(booking_id)
    except grpc.RpcError as exc:
        _grpc_error_to_http(exc)

    conn2 = get_connection()
    try:
        with conn2:
            with conn2.cursor() as cur:
                cur.execute(
                    "UPDATE bookings SET status = 'CANCELLED', updated_at = NOW() WHERE id = %s RETURNING *",
                    (booking_id,),
                )
                updated = cur.fetchone()
    finally:
        conn2.close()

    logger.info("Booking %s cancelled", booking_id)
    return _booking_row_to_dict(updated)


@router.get("/bookings")
def list_bookings(user_id: str = Query(..., description="User ID to filter bookings")):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM bookings WHERE user_id = %s ORDER BY created_at DESC",
                (user_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return {"bookings": [_booking_row_to_dict(r) for r in rows]}
