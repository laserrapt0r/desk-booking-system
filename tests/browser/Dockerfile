# Testumgebung der Browser-Tests: Chromium aus Debian + Playwright als Steuerung
# (Playwright lädt keinen eigenen Browser herunter; sein Node braucht libatomic1). Wird nur von lauf.sh gebaut.
FROM debian:12-slim
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends chromium fonts-dejavu-core libatomic1 \
      python3-pip python3-pytest python3-requests python3-websocket >/dev/null \
 && rm -rf /var/lib/apt/lists/*
RUN pip install -q --no-cache-dir --break-system-packages playwright==1.66.1 pytest-xdist==3.6.1
