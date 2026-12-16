FROM oven/bun:1-slim AS builder

WORKDIR /app
COPY package.json /app/package.json
RUN bun install

COPY . /app
RUN bun run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
