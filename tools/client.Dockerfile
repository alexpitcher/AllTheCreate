# What a game client needs to run without a screen or a graphics card. Holds no code from this repository.
# Ubuntu 24.04 matches the runner, and its python3 is 3.12.
FROM ubuntu:24.04
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends python3 xvfb xauth x11-xserver-utils libgl1 libgl1-mesa-dri libglx-mesa0 \
      libegl1 libxrandr2 libxinerama1 libxcursor1 libxi6 libxxf86vm1 libxtst6 libxrender1 libasound2t64 \
      libfreetype6 fontconfig fonts-dejavu-core libflite1 \
 && rm -rf /var/lib/apt/lists/* \
 # Only root may create this folder, and the client does not run as root.
 && mkdir -p -m 1777 /tmp/.X11-unix
