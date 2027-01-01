# The sandbox for jobs on Atlas's own project (TEAM-03): the real program, and the packages that Atlas's tests need, so that
# they run without a network. From the repository root, after atlas/box-claude.Dockerfile:
#   docker build -f atlas/box-atlas.Dockerfile -t atlas-box-atlas .
FROM atlas-box-claude
USER 0
COPY atlas/requirements.txt /opt/agent/requirements.txt
RUN pip install --no-cache-dir --require-hashes --only-binary :all: -r /opt/agent/requirements.txt
USER 10001:10001
