# syntax=docker/dockerfile:1

FROM rust:1-slim-bookworm AS builder
WORKDIR /app

# Cache dependencies
COPY Cargo.toml Cargo.lock ./
RUN mkdir -p src \
 && printf 'fn main(){}\n' > src/main.rs \
 && printf '' > src/lib.rs \
 && cargo build --release \
 && rm -rf src

# Build app
COPY src ./src
RUN cargo build --release

FROM debian:bookworm-slim
WORKDIR /app

# Runtime data needed by the server
COPY --from=builder /app/target/release/flagbrary /usr/local/bin/flagbrary
COPY flags ./flags
COPY countries.json ./countries.json

ENV BIND_ADDR=0.0.0.0:5000
ENV FLAGBRARY_ROOT=/app
EXPOSE 5000

CMD ["flagbrary"]
