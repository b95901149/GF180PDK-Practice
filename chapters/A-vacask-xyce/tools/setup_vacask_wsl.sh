#!/bin/bash
# Appendix A: install VACASK 0.3.4 in WSL Ubuntu and convert the GF180 ngspice models.
#
#   bash docs/vacask_tutorial/tools/setup_vacask_wsl.sh
#
# Result:
#   /opt/vacask/vacask_0.3.4_linux-x86_64/   simulator + OpenVAF-Reloaded + Python helpers
#   /root/vacask_pdk/gf180mcuD/libs.tech/vacask/models/   converted GF180 models
#   ~/.vacask_env                             source this before running vacask
set -e
VER=0.3.4
URL=https://codeberg.org/arpadbuermen/VACASK/releases/download/_${VER}/vacask_${VER}_linux-x86_64.tar.gz
SHA=780949fc75181d5839cc8c8091e05c2ca2e70a73c9f920e88553228061c44027
REPO=$(cd "$(dirname "$0")/../../.." && pwd)            # openPDK repo root
MODELS=$REPO/pdk/Chipathon2025/models_updated_2025.07.19/ngspice   # same cards as chapter 0
PREFIX=/opt/vacask
VROOT=$PREFIX/vacask_${VER}_linux-x86_64
PDK_ROOT=/root/vacask_pdk
PDK=gf180mcuD

echo "== 1. runtime libraries (KLU, OpenBLAS)"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq libklu2 libopenblas0 python3-numpy python3-matplotlib curl >/dev/null

echo "== 2. download and unpack VACASK $VER"
mkdir -p "$PREFIX" /root/dl
cd /root/dl
[ -f "$(basename $URL)" ] || curl -sL -o "$(basename $URL)" "$URL"
echo "$SHA  $(basename $URL)" | sha256sum -c -
[ -x "$VROOT/bin/vacask" ] || tar -xzf "$(basename $URL)" -C "$PREFIX"
ldd "$VROOT/bin/vacask" | grep -q "not found" && { echo "missing libraries"; ldd "$VROOT/bin/vacask" | grep "not found"; exit 1; }

echo "== 3. convert GF180 ngspice models (gf180tovc)"
mkdir -p "$PDK_ROOT/$PDK/libs.tech/ngspice"
cp "$MODELS"/*.ngspice "$PDK_ROOT/$PDK/libs.tech/ngspice/"
cd "$PDK_ROOT/$PDK/libs.tech/ngspice"
PDK_ROOT=$PDK_ROOT PDK=$PDK PYTHONPATH=$VROOT/lib/vacask/python python3 -m gf180tovc > /root/dl/gf180tovc.log
ls "$PDK_ROOT/$PDK/libs.tech/vacask/models"

# Patch: resistor/MIM subcircuits keep ngspice defaults like "r_length=l".
# ngspice never evaluates them when the instance gives r_length, but VACASK
# evaluates every default; "l" does not exist, so the parameter is dropped and
# the instance fails with "Parameter 'r_length' not found". Use 1 um defaults.
# Patch 2: ngspice's built-in circuit temperature "temper" is "$temp" in VACASK.
sed -i -E -e 's/^parameters ([rc]_(length|width))=[lw]$/parameters \1=1e-6/' \
          -e 's/\btemper\b/$temp/g' \
    "$PDK_ROOT/$PDK/libs.tech/vacask/models/"*.lib

echo "== 4. ~/.vacaskrc.toml (lets every folder find the converted PDK models)"
cat > ~/.vacaskrc.toml <<'TOML'
# VACASK user configuration: search the converted GF180 models
[Paths]
include_path_prefix = [ "$(PDK_ROOT)/$(PDK)/libs.tech/vacask/models" ]
TOML

echo "== 5. environment file ~/.vacask_env"
cat > ~/.vacask_env <<ENV
export PATH=$VROOT/bin:\$PATH
export PDK_ROOT=$PDK_ROOT
export PDK=$PDK
export PYTHONPATH=$VROOT/lib/vacask/python:\$PYTHONPATH
ENV
. ~/.vacask_env
vacask -dp | sed -n '/Simulator binary/,/Python path/p'
echo "done: run 'source ~/.vacask_env' in each new shell"
