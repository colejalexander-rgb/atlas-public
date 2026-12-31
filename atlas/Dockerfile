FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
WORKDIR /srv/atlas
COPY atlas/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /state && chown 10001 /state
COPY atlas/*.py atlas/index.html atlas/loc*.json ./
COPY atlas/adapters ./adapters
COPY bridge/bridge.py bridge/sample-GigCheck-shifts.csv /srv/bridge/
COPY finance/finance.py finance/bills.py finance/figures.js finance/plan.js /srv/finance/
COPY gigcheck/core.js /srv/gigcheck/
COPY burble/weather.js /srv/burble/
COPY sdr/sdr.py /srv/sdr/
COPY media/media.py /srv/media/
COPY experiments/lab.py experiments/register.json /srv/experiments/
USER 10001
ENV ATLAS_DB=/state/atlas.db
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health',timeout=3).close()"
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
