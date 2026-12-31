# The gateway between an agent's sandbox and one AI provider. From the repository root:
#   docker build -f atlas/gate.Dockerfile -t atlas-gate .
# It holds the proxy of Anthropic's sandbox-runtime (Apache-2.0), exactly the versions in atlas/gate/package-lock.json,
# and Atlas's own program that decides each request. It holds no sign-in: gate.py hands one over when it starts a gateway.
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS proxy
WORKDIR /opt/gate
COPY atlas/gate/package.json atlas/gate/package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
COPY --from=proxy /usr/local/bin/node /usr/local/bin/node
COPY --from=proxy /opt/gate /opt/gate
COPY atlas/gatekeeper.py atlas/fake_upstream.py /opt/gate/
# The folder that a gateway shares with its sandbox. A new volume there takes over this owner.
RUN mkdir -p /run/gate && chown 10002:10002 /run/gate && chmod 0755 /run/gate && node --version && openssl version
USER 10002:10002
ENTRYPOINT ["python3","-B","/opt/gate/gatekeeper.py"]
