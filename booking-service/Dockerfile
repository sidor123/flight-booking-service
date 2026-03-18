FROM python:3.11-slim

WORKDIR /app

COPY booking-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN mkdir -p app/generated

COPY proto/ proto/
RUN python -m grpc_tools.protoc \
    -I proto \
    -I /usr/local/lib/python3.11/site-packages/grpc_tools/_proto \
    --python_out=app/generated \
    --grpc_python_out=app/generated \
    proto/flight.proto

RUN sed -i 's/^import flight_pb2/from app.generated import flight_pb2/' app/generated/flight_pb2_grpc.py

COPY booking-service/app/ app/
COPY booking-service/migrations/ migrations/

RUN touch app/__init__.py app/generated/__init__.py

ENV PYTHONPATH=/app

CMD ["python", "-m", "app.main"]
