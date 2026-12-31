#!/bin/sh
# Instala Olaf, el programa que reconoce las canciones de la biblioteca, al construir las imágenes.
#
# Un índice solo vale para la versión que lo creó: para cambiarla hay que vaciar data/library.
# Las sumas son las que publica GitHub en https://github.com/JorenSix/Olaf/releases/tag/v4.3.1
set -eu

VERSION=4.3.1
case "$(dpkg --print-architecture)" in
    arm64)
        PLATFORM=aarch64
        SHA256=ad5203063e2fd14b35d02e615d792503fc7bb81818addf8a5d6fdecfc7d3f192 ;;
    amd64)
        PLATFORM=x86_64
        SHA256=7668ecbcb0026cfa1671c4ab825bbaa7805d680e1ff4b4ce1f161e0e1f25d49a ;;
    *)
        echo "Olaf no está disponible para esta arquitectura" >&2
        exit 1 ;;
esac

folder=$(mktemp -d)
cd "$folder"
# La imagen de Python no trae curl ni wget
python -c "import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], 'olaf.tar.gz')" \
    "https://github.com/JorenSix/Olaf/releases/download/v$VERSION/olaf_cli-linux-$PLATFORM.tar.gz"
echo "$SHA256  olaf.tar.gz" | sha256sum --check --quiet
tar -xzf olaf.tar.gz

install -m 755 olaf /usr/local/bin/olaf
# El programa es AGPL-3.0 e incluye otros: sus licencias y la dirección de su código tienen que ir con él
licenses=/usr/share/doc/olaf
mkdir -p "$licenses"
cp -r LICENSE COPYING.* FFmpeg.md LMDB-* vendor "$licenses/"
echo "Código fuente de Olaf $VERSION: https://github.com/JorenSix/Olaf/tree/v$VERSION" > "$licenses/SOURCE"
cd /
rm -r "$folder"
