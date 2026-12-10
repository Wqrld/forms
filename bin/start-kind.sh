#!/bin/sh
# Creates a local kind cluster (registry on localhost:5001, ingress-nginx, mkcert TLS for
# *.127.0.0.1.nip.io, namespace "forms", certifi configmap with the mkcert CA).
# Requires docker, kind, kubectl, mkcert. Same cluster script as the other La Suite apps.
curl https://raw.githubusercontent.com/numerique-gouv/tools/refs/heads/main/kind/create_cluster.sh | bash -s -- forms
