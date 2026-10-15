# Etapa 1: compila la aplicación React con Node.
FROM node:22-alpine AS compilacion
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY . .
RUN npm run build

# Etapa 2: Caddy sirve los archivos compilados, termina HTTPS y reenvía /api a Django.
FROM caddy:2.10-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=compilacion /app/dist /srv/app
