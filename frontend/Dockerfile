FROM node:24-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:24-bookworm-slim AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3100 \
    HOSTNAME=0.0.0.0
RUN useradd --system --uid 10001 synora
COPY --from=build --chown=synora:synora /app/.next/standalone ./
COPY --from=build --chown=synora:synora /app/.next/static ./.next/static
COPY --from=build --chown=synora:synora /app/public ./public
USER synora
EXPOSE 3100
CMD ["node", "server.js"]
