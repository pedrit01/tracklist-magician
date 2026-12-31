#!/bin/sh
# Prueba la interfaz con un navegador real y un motor simulado, todo en Docker.
#
#   docker/e2e.sh                 # compila y ejecuta todo
#   docker/e2e.sh tracklist       # solo e2e/tracklist.spec.ts
#
# Cada archivo de pruebas tiene su propio servidor, para ejecutarlos a la vez.
set -eu
cd "$(dirname "$0")/.."

modules="-v $PWD/frontend:/app -v tlm-node-modules:/app/node_modules -w /app"
# shellcheck disable=SC2086
docker run --rm $modules node:22-alpine sh -c "test -d node_modules/vite || npm ci; npm run build" >/dev/null

run() {
    server="tlm-e2e-$1"
    docker run -d --rm --name "$server" -v "$PWD":/app:ro tlm-dev python -m tests.e2e.server >/dev/null
    # shellcheck disable=SC2086
    docker run --rm --init --ipc=host --network "container:$server" $modules mcr.microsoft.com/playwright:v1.66.1-noble \
        sh -c "until curl -sf localhost:8001/api/health >/dev/null; do sleep 0.3; done; npx playwright test $1.spec.ts --reporter=line" \
        && result=0 || result=1
    docker stop "$server" >/dev/null
    return $result
}

pids=""
for name in ${1:-analysis archive connection library tracklist}; do
    run "$name" &
    pids="$pids $!"
done
failed=0
for pid in $pids; do
    wait "$pid" || failed=1
done
exit $failed
