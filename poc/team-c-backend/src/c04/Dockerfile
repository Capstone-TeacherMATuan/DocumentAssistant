FROM node:24.11.1-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY --chown=node:node server.mjs schema.sql ./
COPY --chown=node:node web ./web
USER node
EXPOSE 8080
CMD ["node","server.mjs"]
