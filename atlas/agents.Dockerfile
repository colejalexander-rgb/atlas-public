# Where the loop that starts agents lives (TEAM-03). From the repository root:
#   docker build -f atlas/agents.Dockerfile -t atlas-agents .
# It holds Git, Docker's own program and one small file that takes Atlas's code from the Atlas beside it. No sign-in.
FROM docker:29.10.2-cli@sha256:cc8dfc3346c62e18fef4a763004e6a4a09edbe23c2796b5a531bc416fea27439 AS docker

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=docker /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
COPY atlas/agents-start.py /opt/agents-start.py
CMD ["python3","-B","/opt/agents-start.py"]
