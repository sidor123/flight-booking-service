import logging
import time
from concurrent import futures

import grpc

from app.auth import ApiKeyInterceptor
from app.servicer import FlightServicer
import app.generated.flight_pb2_grpc as pb2_grpc

logger = logging.getLogger(__name__)

GRPC_PORT = 50051


def serve():
    interceptors = [ApiKeyInterceptor()]
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10),
        interceptors=interceptors,
    )
    pb2_grpc.add_FlightServiceServicer_to_server(FlightServicer(), server)
    server.add_insecure_port(f"[::]:{GRPC_PORT}")
    server.start()
    logger.info("Flight Service gRPC server started on port %d", GRPC_PORT)
    server.wait_for_termination()
