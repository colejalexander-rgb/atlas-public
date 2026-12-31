# The sandbox that an agent's program and tests run in. From the repository root:
#   docker build -f atlas/box.Dockerfile -t atlas-box .
# It holds Python and the pretend AI, and no tokens. box.py adds the limits when it starts one.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
COPY atlas/fake_provider.py atlas/sample_work.py atlas/gate_relay.py /opt/agent/
USER 10001:10001
