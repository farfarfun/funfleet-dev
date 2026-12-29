FROM node:24-bookworm-slim
RUN npm install --global --ignore-scripts --no-audit --no-fund @openai/codex@0.154.0 \
    && codex --version && npm cache clean --force
USER 65534:65534
WORKDIR /tmp
