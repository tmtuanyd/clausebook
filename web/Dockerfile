# Build from the repository root, because the recorded answers are in data/:
#   docker build -f web/Dockerfile --build-arg API_URL=http://api:4115 .
FROM node:24-slim AS build
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY data /app/data
COPY web ./
# Next.js writes the address of the API into the build, so another address needs a new build.
ARG API_URL=http://api:4115
ENV API_URL=$API_URL NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production PORT=4105 HOSTNAME=0.0.0.0 NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node /app/web/.next/standalone ./
COPY --from=build --chown=node /app/web/.next/static ./.next/static
COPY --from=build --chown=node /app/web/public ./public
USER node
EXPOSE 4105
CMD ["node", "server.js"]
