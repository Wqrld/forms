FROM node:22-alpine AS frontend-deps

WORKDIR /home/frontend/

COPY ./src/frontend/package.json ./package.json
COPY ./src/frontend/yarn.lock ./yarn.lock
COPY ./src/frontend/apps/forms/package.json ./apps/forms/package.json

RUN yarn install --frozen-lockfile

COPY .dockerignore ./.dockerignore
COPY ./src/frontend/apps/forms ./apps/forms

### ---- Front-end builder image ----
FROM frontend-deps AS forms

WORKDIR /home/frontend/apps/forms

FROM frontend-deps AS forms-dev

WORKDIR /home/frontend/apps/forms

ENV PORT=3000
EXPOSE 3000

RUN yarn build-theme
CMD ["yarn", "dev"]

# Tilt will rebuild forms target so, we dissociate forms and forms-builder
# to avoid rebuilding the app at every changes.
FROM forms AS forms-builder

WORKDIR /home/frontend/apps/forms

ARG API_ORIGIN
ENV NEXT_PUBLIC_API_ORIGIN=${API_ORIGIN}

RUN yarn build

# ---- Front-end image ----
FROM nginxinc/nginx-unprivileged:alpine3.22 AS frontend-production

# Upgrade system packages to install security updates
USER root
RUN apk update && \
  apk upgrade && \
  rm -rf /var/cache/apk/*

# Un-privileged user running the application (never root, unless overridden)
ARG DOCKER_USER=1001:127
USER ${DOCKER_USER}

COPY --from=forms-builder \
    /home/frontend/apps/forms/out \
    /usr/share/nginx/html

COPY ./src/frontend/apps/forms/conf/default.conf /etc/nginx/conf.d
COPY ./docker/files/usr/local/bin/entrypoint /usr/local/bin/entrypoint

ENTRYPOINT [ "/usr/local/bin/entrypoint" ]

CMD ["nginx", "-g", "daemon off;"]
