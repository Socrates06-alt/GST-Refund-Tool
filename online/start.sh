#!/bin/sh
# Puts the tool online on this server, or brings it up to date. Nothing saved is ever removed.
set -eu
cd "$(dirname "$0")"
command -v docker >/dev/null || { echo "Install Docker first: https://docs.docker.com/engine/install"; exit 1; }

if [ ! -f .env ]; then
    printf "Web address, such as refund.example.com: "
    read -r site
    umask 077
    printf 'SITE=%s\nDATABASE_PASSWORD=%s\n' "$site" "$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')" > .env
    new=yes
fi

docker compose up --detach --build --wait

if [ "${new:-}" ]; then
    added=
    until [ "$added" ]; do
        printf "Your email, to sign in: "
        read -r email
        docker compose exec web python -m app.setup.accounts add "$email" && added=yes
    done
fi
echo "The tool is at https://$(sed -n 's/^SITE=//p' .env)"
