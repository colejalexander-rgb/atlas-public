# The sandbox with the real Claude Code program in it, for its rehearsal against a stand-in (GATE-02). From the repository root,
# after the plain sandbox image:
#   docker build -f atlas/box-claude.Dockerfile -t atlas-box-claude .
# It holds the program exactly as atlas/box-claude/package-lock.json names it, and no sign-in. Claude Code is not open source:
# build this image where it is used and do not pass it on.
FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e AS program
WORKDIR /opt/claude
COPY atlas/box-claude/package.json atlas/box-claude/package-lock.json ./
# The package brings one program for each kind of computer. Take the one for this one, and not the one for another C library.
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund \
 && for d in node_modules/@anthropic-ai/claude-code-linux-*; do case "$d" in *musl) ;; *) cp "$d/claude" /opt/claude/claude ;; esac; done \
 && test -x /opt/claude/claude

FROM atlas-box
USER 0
COPY --from=program /opt/claude/claude /usr/local/bin/claude
USER 10001:10001
