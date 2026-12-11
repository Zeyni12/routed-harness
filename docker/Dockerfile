FROM node:22-slim

RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN npm install -g @earendil-works/pi-coding-agent@0.74.2

WORKDIR /work
# Copy your routing plugin/extension files into /work or Pi's extension directory
COPY interim/evidence/routing-plugin.ts /work/routing-plugin.ts

