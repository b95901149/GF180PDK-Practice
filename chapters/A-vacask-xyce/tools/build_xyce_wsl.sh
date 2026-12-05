#!/bin/bash
# Appendix A: build Xyce (serial) from the official Sandia sources in WSL Ubuntu.
#   bash docs/vacask_tutorial/tools/build_xyce_wsl.sh      (about 30-60 min on 12 cores)
# Result: /opt/xyce/bin/Xyce
set -e
XYCE_VER=7.10.0
TRI_TAG=trilinos-release-14-4-0
SRC=/root/xyce_src
PREFIX=/opt/xyce
NJ=$(nproc)

echo "== 1. build dependencies"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential gfortran cmake bison flex \
    libfftw3-dev libsuitesparse-dev libblas-dev liblapack-dev libtool autoconf automake curl >/dev/null

echo "== 2. sources (GitHub: Xyce/Xyce, trilinos/Trilinos)"
mkdir -p $SRC && cd $SRC
[ -d Xyce-Release-$XYCE_VER ] || curl -sL https://github.com/Xyce/Xyce/archive/refs/tags/Release-$XYCE_VER.tar.gz | tar -xz
[ -d Trilinos-$TRI_TAG ] || curl -sL https://github.com/trilinos/Trilinos/archive/refs/tags/$TRI_TAG.tar.gz | tar -xz

echo "== 3. Trilinos (configured with Xyce's own initial cache)"
# GCC 15 (Ubuntu 26.04) turns -Wtemplate-body into an error; Trilinos 14.4's
# kokkos-kernels has an unused template that trips it, hence -Wno-template-body.
mkdir -p $SRC/build-trilinos && cd $SRC/build-trilinos
[ -f CMakeCache.txt ] || cmake -C $SRC/Xyce-Release-$XYCE_VER/cmake/trilinos/trilinos-base.cmake \
    -D CMAKE_INSTALL_PREFIX=$PREFIX/trilinos \
    -D CMAKE_CXX_FLAGS="-Wno-template-body" \
    -D AMD_LIBRARY_DIRS=/usr/lib/x86_64-linux-gnu \
    -D TPL_AMD_INCLUDE_DIRS=/usr/include/suitesparse \
    $SRC/Trilinos-$TRI_TAG > cmake.log
make -j$NJ install > make.log 2>&1

echo "== 4. Xyce"
mkdir -p $SRC/build-xyce && cd $SRC/build-xyce
[ -f CMakeCache.txt ] || cmake -D CMAKE_INSTALL_PREFIX=$PREFIX -D Trilinos_ROOT=$PREFIX/trilinos \
    $SRC/Xyce-Release-$XYCE_VER > cmake.log
cmake --build . -j $NJ -t install > make.log 2>&1
$PREFIX/bin/Xyce -v
echo "done: add /opt/xyce/bin to PATH"
