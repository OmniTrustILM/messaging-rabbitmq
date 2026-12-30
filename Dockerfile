FROM rabbitmq:4.4.2

LABEL org.opencontainers.image.authors="ILM <ilm@omnitrust.com>" \
      org.opencontainers.image.title="ILM RabbitMQ" \
      org.opencontainers.image.description="RabbitMQ image for ILM with current operating system packages" \
      org.opencontainers.image.source="https://github.com/OmniTrustILM/messaging-rabbitmq"

# The workflows pass a new value in every run, so the upgrade below never comes from the build cache.
ARG PACKAGES_REFRESHED

# The service manager pebble comes with the Ubuntu base image and is not used here.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* && rm -f /usr/bin/pebble
USER 999:0
