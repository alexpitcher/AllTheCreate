#!/usr/bin/env bash
# Join a server with a game client, in a container without credentials, because it runs the code under test.
# Usage: tools/client_box.sh prepare|run|single <folder with server/mods and client/mods> <repository under test> [join.py or single.py options]
# `prepare` fetches the client and installs the server. It may run while the mods are still downloading.
# Needs JAVA_HOME_21_X64 for the game and JAVA_HOME_25_X64 for HeadlessMC. Logs go to $RESULTS/logs.
# $IMAGE_CACHE is an optional folder that keeps the container image and both installs between runs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
action=$1 folder=$(realpath -m "$2") source=$(realpath "$3")
shift 3
results=${RESULTS:-$folder/results}
headlessmc=https://github.com/headlesshq/headlessmc/releases/download/3.0.0-RC9/headlessmc.jar
sha256=a343a7c51e48c566a5cd408bd0012ddf091ea105ecc31daff00af600d3a7218a
mkdir -p "$folder"/{server,client,HeadlessMC,minecraft} "$results/logs"

box() {
  # No key, token or host process is reachable in here. Do not add any.
  local opts=()
  [ -z "${ATC_LAB_RUN_ID:-}" ] || opts+=(--label "atc.lab.run=$ATC_LAB_RUN_ID")
  if [[ "$action" = run || "$action" = single ]] && [ "${ATC_LAB_ISOLATED:-}" = 1 ]; then
    # Both JVMs share loopback; no connection to the VM or estate is needed.
    local cpus memory
    cpus=${ATC_LAB_CPUS:-$(nproc)}
    memory=${ATC_LAB_MEMORY_GB:-24}
    [[ $cpus =~ ^[1-9][0-9]*$ && $memory =~ ^[1-9][0-9]*$ ]] || return 1
    (( cpus <= $(nproc) && memory >= 24 && memory <= 48 )) || return 1
    (( cpus <= 12 )) || cpus=12
    opts+=(--network none --memory "${memory}g" --cpus "$cpus" --pids-limit 4096)
  fi
  if [ "$action" = single ] && [ "${ATC_LAB_GPU:-}" = 1 ]; then
    # This display belongs ONLY to the disposable worker, never a desktop or Plex.
    [ "${ATC_LAB_ISOLATED:-}" = 1 ] || return 1
    [ -S /tmp/.X11-unix/X99 ] && [ -f "${ATC_GPU_XAUTHORITY:-}" ] || return 1
    opts+=(--gpus device=0 -e NVIDIA_DRIVER_CAPABILITIES=graphics,display,utility -e DISPLAY=:99
           -e XAUTHORITY=/atc-xauthority
           -v /tmp/.X11-unix/X99:/tmp/.X11-unix/X99:ro
           -v "$ATC_GPU_XAUTHORITY:/atc-xauthority:ro")
  fi
  docker run "${opts[@]}" --rm --init --user "$(id -u):$(id -g)" --cap-drop ALL --security-opt no-new-privileges --shm-size 1g \
    -e HOME=/tmp -e PYTHONUNBUFFERED=1 -e PYTHONDONTWRITEBYTECODE=1 -e HMC_FILES_LOCATION=/join/HeadlessMC \
    -e JAVA_TOOL_OPTIONS=-Djavax.net.ssl.trustStore=/cacerts -e GITHUB_STEP_SUMMARY=/results/summary.md \
    -v "$(readlink -f "$JAVA_HOME_21_X64/lib/security/cacerts"):/cacerts:ro" \
    -v "$JAVA_HOME_21_X64:/opt/java:ro" -v "$JAVA_HOME_25_X64:/opt/java25:ro" \
    -v "$source:/work:ro" -v "$folder:/join" -v "$results:/results" -w /join "$@"
}

build_image() {
  local saved=${IMAGE_CACHE:+$IMAGE_CACHE/client.tar.zst} mirror limit=90
  if [ -f "$saved" ] && zstd -dc "$saved" | docker load; then return; fi
  # A stalled package download once used up the whole job, so give up early and try the other mirror.
  for mirror in http://azure.archive.ubuntu.com/ubuntu/ http://archive.ubuntu.com/ubuntu/; do
    if timeout -k 5 $limit docker build --progress=plain --build-arg "MIRROR=$mirror" -t atc-client - < "$here/client.Dockerfile"; then
      [ -z "$saved" ] || { mkdir -p "$IMAGE_CACHE"; docker save atc-client | zstd -q -T0 -f -o "$saved"; }
      return
    fi
    echo "Building with $mirror failed or took over $limit seconds"
    limit=60
  done
  return 1
}

install_games() {
  local version saved failed=0
  version=$(jq -r .neoforge "$source/manifest.json")
  [[ $version =~ ^[0-9.]+$ ]] || { echo "Unexpected NeoForge version"; return 1; }
  saved=${IMAGE_CACHE:+$IMAGE_CACHE/games-$version.tar.zst}
  if [ -f "$saved" ] && zstd -dc "$saved" | tar -x -C "$folder"; then return; fi
  box python:3.12-slim-trixie sh -c 'PATH=/opt/java/bin:$PATH exec python /work/tools/smoke.py --work /join/server --accept-eula --install-only' \
    > "$logs/server.log" 2>&1 & local server=$!
  box python:3.12-slim-trixie /opt/java25/bin/java -jar headlessmc.jar version install neoforge 1.21.1 \
    > "$logs/client.log" 2>&1 & local client=$!
  wait $server || { echo "Installing the server failed"; tail -30 "$logs/server.log"; failed=1; }
  wait $client || { echo "Installing the client failed"; tail -30 "$logs/client.log"; failed=1; }
  [ $failed = 0 ] || return 1
  [ -z "$saved" ] || { mkdir -p "$IMAGE_CACHE"
    tar -c -C "$folder" --exclude=./server/mods --exclude=./client/mods ./server ./client ./minecraft ./HeadlessMC | zstd -q -T0 -f -o "$saved"; }
}

case $action in
  prepare)
    curl -fsSL --retry 3 -o "$folder/headlessmc.jar" "$headlessmc"
    echo "$sha256  $folder/headlessmc.jar" | sha256sum -c -
    cat > "$folder/HeadlessMC/config.properties" <<'CONFIG'
hmc.java.versions=/opt/java
hmc.files.game=/join/client
hmc.files.game-for-each-version=false
hmc.files.mc=/join/minecraft
hmc.jline.enabled=false
hmc.launcher.crash-report-watcher=true
CONFIG
    # Outside every folder that a container can write to, so nothing in there can turn a log into a link.
    logs=$(mktemp -d)
    # The image does not depend on the games.
    build_image > "$logs/image.log" 2>&1 & image=$!
    failed=0
    install_games || failed=1
    wait $image || { echo "Building the image failed"; tail -30 "$logs/image.log"; failed=1; }
    if [ $failed = 0 ] && [ "${ATC_LAB_ISOLATED:-}" = 1 ]; then
      # Installing leaves out the sounds and languages, which the first launch fetches. `run` has no network to do that.
      box atc-client xvfb-run -a /opt/java25/bin/java -Dhmc.xvfb.check=true -jar headlessmc.jar launch --offline --dry-run \
        "neoforge-$(jq -r .neoforge "$source/manifest.json")" > "$logs/assets.log" 2>&1 \
        || { echo "Fetching the client's assets failed"; tail -30 "$logs/assets.log"; failed=1; }
    fi
    exit $failed
    ;;
  run)
    box atc-client sh -c 'PATH=/opt/java/bin:$PATH
      python3 /work/tools/join.py --server server --client client --headlessmc headlessmc.jar --java /opt/java25/bin/java --accept-eula "$@"
      code=$?
      for side in server client; do
        mkdir -p "/results/logs/$side"
        cp "$side"/join-*.log "$side"/logs/latest.log "$side"/logs/atccompat-freezes.log "$side"/crash-reports/*.txt "/results/logs/$side/" 2>/dev/null
      done
      exit $code' join "$@"
    ;;
  single)
    # One game, with the world in it. See tools/single.py.
    box atc-client sh -c 'PATH=/opt/java/bin:$PATH
      python3 /work/tools/single.py --client client --headlessmc headlessmc.jar --java /opt/java25/bin/java "$@"
      code=$?
      mkdir -p /results/logs/client
      cp client/join-*.log client/logs/latest.log client/logs/atccompat-freezes.log client/logs/kubejs/client.log client/join-gc.log client/crash-reports/*.txt /results/logs/client/ 2>/dev/null
      exit $code' single "$@"
    ;;
  *) echo "Unknown action: $action"; exit 2 ;;
esac
