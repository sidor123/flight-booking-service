import os
import logging

import grpc

import app.generated.flight_pb2 as pb2
import app.generated.flight_pb2_grpc as pb2_grpc

logger = logging.getLogger(__name__)

FLIGHT_SERVICE_HOST = os.environ.get("FLIGHT_SERVICE_HOST", "flight-service:50051")
API_KEY = os.environ.get("FLIGHT_SERVICE_API_KEY", "secret-api-key")
API_KEY_HEADER = "x-api-key"


def _get_channel():
    return grpc.insecure_channel(FLIGHT_SERVICE_HOST)


def _metadata():
    return [(API_KEY_HEADER, API_KEY)]


def search_flights(origin: str, destination: str, date: str = ""):
    with _get_channel() as channel:
        stub = pb2_grpc.FlightServiceStub(channel)
        request = pb2.SearchFlightsRequest(
            origin=origin,
            destination=destination,
            date=date,
        )
        response = stub.SearchFlights(request, metadata=_metadata())
        return response.flights


def get_flight(flight_id: str):
    with _get_channel() as channel:
        stub = pb2_grpc.FlightServiceStub(channel)
        request = pb2.GetFlightRequest(flight_id=flight_id)
        response = stub.GetFlight(request, metadata=_metadata())
        return response.flight


def reserve_seats(flight_id: str, seat_count: int, booking_id: str) -> str:
    with _get_channel() as channel:
        stub = pb2_grpc.FlightServiceStub(channel)
        request = pb2.ReserveSeatsRequest(
            flight_id=flight_id,
            seat_count=seat_count,
            booking_id=booking_id,
        )
        response = stub.ReserveSeats(request, metadata=_metadata())
        return response.reservation_id


def release_reservation(booking_id: str) -> bool:
    with _get_channel() as channel:
        stub = pb2_grpc.FlightServiceStub(channel)
        request = pb2.ReleaseReservationRequest(booking_id=booking_id)
        response = stub.ReleaseReservation(request, metadata=_metadata())
        return response.success
