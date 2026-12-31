# What a game client needs to run without a screen or a graphics card. Holds no code from this repository.
# Ubuntu 24.04 matches the runner, and its python3 is 3.12.
FROM ubuntu:24.04
# client_box.sh tries another mirror when the first one stalls.
ARG MIRROR=http://azure.archive.ubuntu.com/ubuntu/
RUN sed -i -E "s#http://(archive|security).ubuntu.com/ubuntu/?#$MIRROR#" /etc/apt/sources.list.d/ubuntu.sources \
 && printf 'Acquire::Retries "3";\nAcquire::http::Timeout "10";\n' > /etc/apt/apt.conf.d/80-timeouts \
 && echo force-unsafe-io > /etc/dpkg/dpkg.cfg.d/no-sync \
 && apt-get update -qq \
 && apt-get install -y -q --no-install-recommends python3 xvfb xauth x11-xserver-utils libgl1 libgl1-mesa-dri libglx-mesa0 \
      libegl1 libxrandr2 libxinerama1 libxcursor1 libxi6 libxxf86vm1 libxtst6 libxrender1 libasound2t64 \
      libfreetype6 fontconfig fonts-dejavu-core libflite1 xdotool scrot \
 && rm -rf /var/lib/apt/lists/* \
 # Only root may create this folder, and the client does not run as root.
 && mkdir -p -m 1777 /tmp/.X11-unix

