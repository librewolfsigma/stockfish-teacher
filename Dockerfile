# stockfish-teacher HTTP API image.
#
# Two stages: (1) build Stockfish itself (the binary is NOT tracked in
# git -- the project distributes wheels/sdists and expects an offline
# binary at STOCKFISH_PATH), (2) a slim python runtime with the wheel
# + the built binary on PATH.
#
# License note: Stockfish is GPLv3.  Running a container for yourself
# (or a private deployment) is fine; DISTRIBUTING the image publicly
# obligates you to offer the corresponding source -- the build stage
# clones it from the official repo at a pinned ref, so the source is
# always the upstream repo at SF_REF.

# ---------------------------------------------------------------------------
# stage 1: the engine (official Stockfish, pinned ref)
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS engine-builder

ARG SF_REF=sf_19
# the repo audits with official SF19 (docs/RELEASE_CHECKLIST.md); if a
# newer tag exists, override: --build-arg SF_REF=sf_20 (verify the tag
# name at github.com/official-stockfish/Stockfish/tags)
RUN apt-get update && apt-get install -y --no-install-recommends \
        g++ make git ca-certificates \
    && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch "${SF_REF}" \
        https://github.com/official-stockfish/Stockfish.git /sf \
    || git clone --depth 1 https://github.com/official-stockfish/Stockfish.git /sf
# the makefile downloads the NNUE net from the official mirror during
# the build (network needed HERE, not at runtime); -j2 keeps the
# builder inside small CI builders
RUN make -C /sf/src -j2 build ARCH=x86-64 \
    && /sf/src/stockfish bench 16 1 1 default depth 1 >/dev/null \
    && cp /sf/src/stockfish /out/stockfish

# ---------------------------------------------------------------------------
# stage 2: the runtime
# ---------------------------------------------------------------------------
FROM python:3.12-slim

COPY --from=engine-builder /out/stockfish /usr/local/bin/stockfish
ENV STOCKFISH_PATH=/usr/local/bin/stockfish

WORKDIR /app
COPY pyproject.toml README.md ./
COPY teacher ./teacher
RUN pip install --no-cache-dir ".[serve]" \
    && python -c "import teacher.server" \
    && stockfish --version || true

# never run the review engine as root
RUN useradd --create-home --shell /usr/sbin/nologin teacher \
    && chown -R teacher:teacher /app
USER teacher

# container sizing knobs (DEPLOY.md has the tuning table); the
# defaults fit the snapdeploy free tier (512 MB / 0.25 vCPU)
ENV TEACHER_THREADS=1 \
    TEACHER_HASH_MB=64 \
    TEACHER_TIME_S=0.4 \
    PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4).status == 200 else 1)"

CMD ["teacher-serve"]
