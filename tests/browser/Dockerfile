# Testumgebung der Browser-Tests: Chromium aus Debian + Playwright als Steuerung
# (Playwright lädt keinen eigenen Browser herunter; sein Node braucht libatomic1). Wird nur von lauf.sh gebaut.
FROM debian:12-slim
RUN apt-get update -qq \
 && apt-get install -y -qq --no-install-recommends chromium fonts-dejavu-core libatomic1 \
      python3-pip python3-pytest python3-requests python3-websocket >/dev/null \
 && rm -rf /var/lib/apt/lists/*
RUN pip install -q --no-cache-dir --break-system-packages playwright==1.66.1 pytest-xdist==3.6.1
# axe-core (MPL-2.0) prüft in test_barrierefreiheit.py die Seiten; nur Testwerkzeug, nicht Teil der Anwendung
ENV AXE_URL=https://registry.npmjs.org/axe-core/-/axe-core-4.14.1.tgz \
    AXE_SHA256=e6b0ce02b84d892e2e33e403485e7f3d6c29e2be6df65daf44d89ba564139745
RUN python3 -c "import hashlib, io, os, tarfile, urllib.request; \
d = urllib.request.urlopen(os.environ['AXE_URL'], timeout=60).read(); \
assert hashlib.sha256(d).hexdigest() == os.environ['AXE_SHA256'], 'axe-core: falsche Prüfsumme'; \
open('/opt/axe.min.js', 'wb').write(tarfile.open(fileobj=io.BytesIO(d)).extractfile('package/axe.min.js').read())"
