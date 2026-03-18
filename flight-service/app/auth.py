import os
import logging
import grpc

logger = logging.getLogger(__name__)

API_KEY = os.environ.get("FLIGHT_SERVICE_API_KEY", "secret-api-key")
API_KEY_HEADER = "x-api-key"


class ApiKeyInterceptor(grpc.ServerInterceptor):
    def intercept_service(self, continuation, handler_call_details):
        metadata = dict(handler_call_details.invocation_metadata)
        provided_key = metadata.get(API_KEY_HEADER)

        if provided_key != API_KEY:
            logger.warning(
                "Unauthenticated call to %s — key missing or invalid",
                handler_call_details.method,
            )

            def unauthenticated_handler(request, context):
                context.abort(
                    grpc.StatusCode.UNAUTHENTICATED,
                    "Missing or invalid API key",
                )

            return grpc.unary_unary_rpc_method_handler(unauthenticated_handler)

        return continuation(handler_call_details)
