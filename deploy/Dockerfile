# One image for the API, the worker and the scheduler: compose.yaml gives each its command.
# Build it from the root of the repository: docker build -f deploy/Dockerfile .

FROM python:3.13-slim-trixie AS programs
# Raise a version together with its two checksums:
#   https://github.com/cli/cli/releases/download/v<version>/gh_<version>_checksums.txt
#   https://downloads.claude.ai/claude-code-releases/<version>/manifest.json
ARG GH_VERSION=2.108.0
ARG CLAUDE_VERSION=2.1.355
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
RUN set -eu; \
    case "$(dpkg --print-architecture)" in \
        amd64) gh_arch=amd64; claude_arch=x64; \
            gh_sum=09e70fd99387e52be0194131aafbac111d3404970ccc0a936f77654bba5f691e; \
            claude_sum=74c5538dddbdbacc701f55ada9b49f5b28790929678fcefe7e2e0c0331e48eb2;; \
        arm64) gh_arch=arm64; claude_arch=arm64; \
            gh_sum=46bb1b078dc84ce817b6a14dc1eeb3e1d7c7e6c16f61a84b73ed8a2f4466df02; \
            claude_sum=9122e782be1afe2477fc686d38ef821670a92d5a9ae1b7a24835bf924b4d9947;; \
        *) echo "There is no gh or claude for this processor" >&2; exit 1;; \
    esac; \
    gh="gh_${GH_VERSION}_linux_${gh_arch}"; \
    curl -fsSL -o /tmp/gh.tar.gz "https://github.com/cli/cli/releases/download/v${GH_VERSION}/${gh}.tar.gz"; \
    echo "${gh_sum}  /tmp/gh.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/gh.tar.gz -C /tmp; \
    install -m 755 "/tmp/${gh}/bin/gh" /usr/local/bin/gh; \
    curl -fsSL -o /usr/local/bin/claude \
        "https://downloads.claude.ai/claude-code-releases/${CLAUDE_VERSION}/linux-${claude_arch}/claude"; \
    echo "${claude_sum}  /usr/local/bin/claude" | sha256sum -c -; \
    chmod 755 /usr/local/bin/claude

FROM node:22-trixie-slim AS web
WORKDIR /web
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --ignore-scripts
COPY apps/web ./
RUN npm run build

FROM python:3.13-slim-trixie
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git openssl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 1000 --create-home app
COPY --from=programs /usr/local/bin/gh /usr/local/bin/claude /usr/local/bin/
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1 UV_NO_CACHE=1
# The packages first: a change of the code does not install them again.
COPY pyproject.toml uv.lock ./
COPY apps/api/pyproject.toml apps/api/
RUN uv sync --locked --no-dev --no-install-workspace
COPY apps/api apps/api
COPY auto-review auto-review
COPY --from=web /web/dist apps/web/dist
# A new volume takes the owner of this folder.
RUN uv sync --locked --no-dev && install -d -o app -g app auto-review/data

# The version of claude changes only with the image. The output of the server comes at once.
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DISABLE_AUTOUPDATER=1
USER app
