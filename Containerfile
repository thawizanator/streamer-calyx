FROM registry.fedoraproject.org/fedora:latest

RUN dnf install -y \
    python3 python3-pip python3-devel gcc binutils git \
    ffmpeg-free-devel pkgconf-pkg-config openssl-devel libffi-devel \
    qt6-qtmultimedia pipewire-alsa pulseaudio-libs \
    libxcb xcb-util-cursor libxkbcommon-x11 libX11 \
    xdg-utils xdotool \
    && dnf clean all

WORKDIR /workspace

COPY requirements.txt /tmp/requirements.txt
RUN python3 -m pip install --no-cache-dir --upgrade pip \
    && python3 -m pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

ENV QT_QPA_PLATFORM=offscreen
CMD ["/bin/bash"]
