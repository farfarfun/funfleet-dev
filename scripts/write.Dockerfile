FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
RUN npm install --global --ignore-scripts --no-audit --no-fund @openai/codex@0.154.0 \
    && codex --version && npm cache clean --force
USER 65534:65534
WORKDIR /tmp
