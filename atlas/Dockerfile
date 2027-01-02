# Counts this copy's lines of code over time (LOC-01). Only the counts reach Atlas: no history, no Git.
# Git is installed in this stage alone, which is thrown away. A chart never stops a build: without Git or
# the full history, Atlas shows the recorded figures and says so. Counting tries Git again if the first try failed.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS lines
ARG GET_GIT="apt-get -o Acquire::Retries=0 -o Acquire::http::Timeout=20 update && apt-get -o Acquire::Retries=0 -o Acquire::http::Timeout=20 install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*"
RUN mkdir /out && (timeout 120 sh -c "$GET_GIT" || echo "Git not installed. Counting will try again")
RUN --mount=type=bind,target=/src (command -v git || timeout 120 sh -c "$GET_GIT") && cd /src && python -B tools/loc.py HEAD /out/loc.json || echo "Lines of code not counted here"

FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
WORKDIR /srv/atlas
COPY atlas/requirements.txt .
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r requirements.txt && mkdir /state && chown 10001 /state
COPY atlas/*.py atlas/index.html atlas/today.js atlas/chain.js atlas/history.js atlas/loc-baseline.json ./
# What the loop's container builds the sandbox and the gateway from (agents_home.py). Atlas itself runs none of it.
COPY atlas/box.Dockerfile atlas/gate.Dockerfile atlas/box-claude.Dockerfile atlas/box-atlas.Dockerfile ./
COPY atlas/gate ./gate
COPY atlas/box-claude ./box-claude
COPY --from=lines /out/ ./
COPY atlas/adapters ./adapters
COPY atlas/page ./page
COPY atlas/whats-new ./whats-new
# The page of each area, which Atlas shows and hands to its agents (NOTES-02).
COPY docs/human/areas/*.md /srv/docs/human/areas/
COPY apps/bridge/bridge.py apps/bridge/sample-GigCheck-shifts.csv /srv/apps/bridge/
COPY apps/finance/finance.py apps/finance/bills.py apps/finance/figures.js apps/finance/plan.js apps/finance/pace.js apps/finance/loans.js apps/finance/subscriptions.js apps/finance/endday.js /srv/apps/finance/
COPY apps/gigcheck/core.js /srv/apps/gigcheck/
COPY apps/burble/weather.js /srv/apps/burble/
COPY apps/sdr/sdr.py /srv/apps/sdr/
COPY apps/media/media.py /srv/apps/media/
COPY apps/experiments/lab.py apps/experiments/shared.py apps/experiments/register.json /srv/apps/experiments/
USER 10001
ENV ATLAS_DB=/state/atlas.db
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health',timeout=3).close()"
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
