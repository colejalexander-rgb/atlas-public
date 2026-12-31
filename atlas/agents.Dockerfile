# Where the loop that starts agents lives (TEAM-03). From the repository root:
#   docker build -f atlas/agents.Dockerfile -t atlas-agents .
# It holds Git, Docker's own program and one small file that takes Atlas's code from the Atlas beside it. No sign-in.
FROM docker:29.1.3-cli@sha256:4fa0ee1f3a7e4354c4ea34558b6d4ee32859baf4973d4c8ccc8e7fe3dd730c04 AS docker

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=docker /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
COPY atlas/agents-start.py /opt/agents-start.py
CMD ["python3","-B","/opt/agents-start.py"]
