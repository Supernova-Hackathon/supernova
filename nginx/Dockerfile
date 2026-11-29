# Stage 1: build the React application (frontend/, owned by Person C).
# Until frontend/package.json exists, the placeholder page is served instead.
FROM node:22.12.0-alpine AS build
WORKDIR /src
COPY . .
RUN if [ -f frontend/package.json ]; then \
      cd frontend \
      && if [ -f package-lock.json ]; then npm ci; else npm install; fi \
      && npm run build \
      && mv dist /out; \
    else \
      mv nginx/placeholder /out; \
    fi

# Stage 2: serve the build and proxy /api to FastAPI.
FROM nginx:1.27.3-alpine
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /out /usr/share/nginx/html
EXPOSE 8080
