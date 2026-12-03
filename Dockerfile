FROM lscr.io/linuxserver/webtop:ubuntu-xfce@sha256:5d7407c07d43e3cfde10f195877b15c886a74590c287e1e6b129137cbcf1f543
# Base image pinned by digest so a rebuild next year gives the same result

USER root

# 1. OBS, ffmpeg and the Intel VAAPI driver inside the container
RUN apt-get update && \
    apt-get install -y obs-studio ffmpeg wget xz-utils libqt6svg6 intel-media-va-driver vainfo && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# 2. Multi-RTMP 0.7.4: stream to several platforms at once
RUN wget -q https://github.com/sorayuki/obs-multi-rtmp/releases/download/0.7.4/obs-multi-rtmp-0.7.4.0-x86_64-linux-gnu.deb -O /tmp/multi.deb && \
    dpkg-deb -x /tmp/multi.deb /tmp/multi_ext && \
    cp /tmp/multi_ext/usr/lib/x86_64-linux-gnu/obs-plugins/obs-multi-rtmp.so /usr/lib/x86_64-linux-gnu/obs-plugins/ && \
    cp -r /tmp/multi_ext/usr/share/obs/obs-plugins/obs-multi-rtmp/ /usr/share/obs/obs-plugins/

# 3. Move Transition 3.2.1: animated transitions between scenes
RUN wget -q https://github.com/exeldro/obs-move-transition/releases/download/3.2.1/move-transition-3.2.1-x86_64-linux-gnu.deb -O /tmp/move.deb && \
    dpkg-deb -x /tmp/move.deb /tmp/move_ext && \
    cp /tmp/move_ext/usr/lib/x86_64-linux-gnu/obs-plugins/move-transition.so /usr/lib/x86_64-linux-gnu/obs-plugins/ && \
    cp -r /tmp/move_ext/usr/share/obs/obs-plugins/move-transition/ /usr/share/obs/obs-plugins/

# 4. Advanced Scene Switcher 1.33.1: switches scenes automatically
RUN wget -q https://github.com/WarmUpTill/SceneSwitcher/releases/download/1.33.1/advanced-scene-switcher-1.33.1-x86_64-linux-gnu.tar.xz -O /tmp/sw.tar.xz && \
    mkdir -p /tmp/sw_ext && tar -xJf /tmp/sw.tar.xz -C /tmp/sw_ext && \
    cp /tmp/sw_ext/lib/x86_64-linux-gnu/obs-plugins/advanced-scene-switcher.so /usr/lib/x86_64-linux-gnu/obs-plugins/ && \
    cp /tmp/sw_ext/lib/x86_64-linux-gnu/obs-plugins/advanced-scene-switcher-lib.so.1 /usr/lib/x86_64-linux-gnu/obs-plugins/ && \
    cp -r /tmp/sw_ext/share/obs/obs-plugins/advanced-scene-switcher/ /usr/share/obs/obs-plugins/ && \
    rm -rf /tmp/*
