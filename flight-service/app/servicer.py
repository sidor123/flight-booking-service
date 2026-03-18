import logging
from datetime import datetime, timezone

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from app.db import get_connection
from app.redis_client import cache_get, cache_set, cache_delete, flight_key, search_key

import app.generated.flight_pb2 as pb2
import app.generated.flight_pb2_grpc as pb2_grpc

logger = logging.getLogger(__name__)


def _row_to_flight(row) -> pb2.Flight:
    """Convert a DB row dict to a Flight protobuf message."""
    dep = Timestamp()
    dep.FromDatetime(row["departure_time"].astimezone(timezone.utc).replace(tzinfo=None))
    arr = Timestamp()
    arr.FromDatetime(row["arrival_time"].astimezone(timezone.utc).replace(tzinfo=None))

    status_map = {
        "SCHEDULED": pb2.SCHEDULED,
        "DEPARTED": pb2.DEPARTED,
        "CANCELLED": pb2.CANCELLED,
        "COMPLETED": pb2.COMPLETED,
    }

    return pb2.Flight(
        id=str(row["id"]),
        flight_number=row["flight_number"],
        airline=row["airline"],
        origin=row["origin"],
        destination=row["destination"],
        departure_time=dep,
        arrival_time=arr,
        total_seats=row["total_seats"],
        available_seats=row["available_seats"],
        price=float(row["price"]),
        status=status_map.get(row["status"], pb2.SCHEDULED),
    )


def _flight_to_dict(flight: pb2.Flight) -> dict:
    return {
        "id": flight.id,
        "flight_number": flight.flight_number,
        "airline": flight.airline,
        "origin": flight.origin,
        "destination": flight.destination,
        "departure_time_seconds": flight.departure_time.seconds,
        "departure_time_nanos": flight.departure_time.nanos,
        "arrival_time_seconds": flight.arrival_time.seconds,
        "arrival_time_nanos": flight.arrival_time.nanos,
        "total_seats": flight.total_seats,
        "available_seats": flight.available_seats,
        "price": flight.price,
        "status": flight.status,
    }


def _dict_to_flight(d: dict) -> pb2.Flight:
    dep = Timestamp(seconds=d["departure_time_seconds"], nanos=d["departure_time_nanos"])
    arr = Timestamp(seconds=d["arrival_time_seconds"], nanos=d["arrival_time_nanos"])
    return pb2.Flight(
        id=d["id"],
        flight_number=d["flight_number"],
        airline=d["airline"],
        origin=d["origin"],
        destination=d["destination"],
        departure_time=dep,
        arrival_time=arr,
        total_seats=d["total_seats"],
        available_seats=d["available_seats"],
        price=d["price"],
        status=d["status"],
    )


def _invalidate_flight_and_search_cache(flight_id: str, origin: str, destination: str):
    cache_delete(flight_key(flight_id))
    try:
        from app.redis_client import get_redis
        r = get_redis()
        pattern = f"search:{origin}:{destination}:*"
        cursor = 0
        while True:
            cursor, keys = r.scan(cursor, match=pattern, count=100)
            for k in keys:
                r.delete(k)
                logger.debug("cache invalidated (search): %s", k)
            if cursor == 0:
                break
    except Exception as exc:
        logger.warning("Failed to invalidate search cache for %s->%s: %s", origin, destination, exc)


class FlightServicer(pb2_grpc.FlightServiceServicer):
    def SearchFlights(self, request, context):
        origin = request.origin.strip().upper()
        destination = request.destination.strip().upper()
        date = request.date.strip()

        if not origin or not destination:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "origin and destination are required")
            return pb2.SearchFlightsResponse()

        cache_key = search_key(origin, destination, date)
        cached = cache_get(cache_key)
        if cached is not None:
            flights = [_dict_to_flight(f) for f in cached]
            return pb2.SearchFlightsResponse(flights=flights)

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                if date:
                    cur.execute(
                        """
                        SELECT * FROM flights
                        WHERE origin = %s
                          AND destination = %s
                          AND departure_date = %s
                          AND status = 'SCHEDULED'
                        ORDER BY departure_time
                        """,
                        (origin, destination, date),
                    )
                else:
                    cur.execute(
                        """
                        SELECT * FROM flights
                        WHERE origin = %s
                          AND destination = %s
                          AND status = 'SCHEDULED'
                        ORDER BY departure_time
                        """,
                        (origin, destination),
                    )
                rows = cur.fetchall()
        finally:
            conn.close()

        flights = [_row_to_flight(r) for r in rows]
        cache_set(cache_key, [_flight_to_dict(f) for f in flights])
        return pb2.SearchFlightsResponse(flights=flights)

    def GetFlight(self, request, context):
        flight_id = request.flight_id.strip()
        if not flight_id:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "flight_id is required")
            return pb2.GetFlightResponse()

        cache_key = flight_key(flight_id)
        cached = cache_get(cache_key)
        if cached is not None:
            return pb2.GetFlightResponse(flight=_dict_to_flight(cached))

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM flights WHERE id = %s", (flight_id,))
                row = cur.fetchone()
        finally:
            conn.close()

        if row is None:
            context.abort(grpc.StatusCode.NOT_FOUND, f"Flight {flight_id} not found")
            return pb2.GetFlightResponse()

        flight = _row_to_flight(row)
        cache_set(cache_key, _flight_to_dict(flight))
        return pb2.GetFlightResponse(flight=flight)

    def ReserveSeats(self, request, context):
        flight_id = request.flight_id.strip()
        seat_count = request.seat_count
        booking_id = request.booking_id.strip()

        if not flight_id or not booking_id or seat_count <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "flight_id, booking_id and seat_count > 0 are required")
            return pb2.ReserveSeatsResponse()

        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT id FROM seat_reservations WHERE booking_id = %s",
                        (booking_id,),
                    )
                    existing = cur.fetchone()
                    if existing is not None:
                        return pb2.ReserveSeatsResponse(reservation_id=str(existing["id"]))

                    cur.execute(
                        "SELECT id, available_seats, origin, destination FROM flights WHERE id = %s FOR UPDATE",
                        (flight_id,),
                    )
                    flight_row = cur.fetchone()
                    if flight_row is None:
                        context.abort(grpc.StatusCode.NOT_FOUND, f"Flight {flight_id} not found")
                        return pb2.ReserveSeatsResponse()

                    if flight_row["available_seats"] < seat_count:
                        context.abort(
                            grpc.StatusCode.RESOURCE_EXHAUSTED,
                            f"Not enough seats: requested {seat_count}, available {flight_row['available_seats']}",
                        )
                        return pb2.ReserveSeatsResponse()

                    origin = flight_row["origin"].strip()
                    destination = flight_row["destination"].strip()

                    cur.execute(
                        "UPDATE flights SET available_seats = available_seats - %s WHERE id = %s",
                        (seat_count, flight_id),
                    )

                    cur.execute(
                        """
                        INSERT INTO seat_reservations (flight_id, booking_id, seat_count, status)
                        VALUES (%s, %s, %s, 'ACTIVE')
                        RETURNING id
                        """,
                        (flight_id, booking_id, seat_count),
                    )
                    reservation_id = str(cur.fetchone()["id"])

            _invalidate_flight_and_search_cache(flight_id, origin, destination)
            logger.info("Reserved %d seats on flight %s, reservation %s", seat_count, flight_id, reservation_id)
            return pb2.ReserveSeatsResponse(reservation_id=reservation_id)
        finally:
            conn.close()

    def ReleaseReservation(self, request, context):
        booking_id = request.booking_id.strip()
        if not booking_id:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "booking_id is required")
            return pb2.ReleaseReservationResponse()

        conn = get_connection()
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT sr.id, sr.flight_id, sr.seat_count,
                               f.origin, f.destination
                        FROM seat_reservations sr
                        JOIN flights f ON f.id = sr.flight_id
                        WHERE sr.booking_id = %s AND sr.status = 'ACTIVE'
                        FOR UPDATE OF sr
                        """,
                        (booking_id,),
                    )
                    reservation = cur.fetchone()
                    if reservation is None:
                        context.abort(
                            grpc.StatusCode.NOT_FOUND,
                            f"Active reservation for booking {booking_id} not found",
                        )
                        return pb2.ReleaseReservationResponse()

                    flight_id = str(reservation["flight_id"])
                    seat_count = reservation["seat_count"]
                    origin = reservation["origin"].strip()
                    destination = reservation["destination"].strip()

                    cur.execute(
                        "UPDATE seat_reservations SET status = 'RELEASED', updated_at = NOW() WHERE id = %s",
                        (reservation["id"],),
                    )

                    cur.execute(
                        "UPDATE flights SET available_seats = available_seats + %s WHERE id = %s",
                        (seat_count, flight_id),
                    )

            _invalidate_flight_and_search_cache(flight_id, origin, destination)
            logger.info("Released reservation for booking %s, returned %d seats to flight %s",
                        booking_id, seat_count, flight_id)
            return pb2.ReleaseReservationResponse(success=True)
        finally:
            conn.close()
