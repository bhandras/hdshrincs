#!/bin/sh
# Builds the fallback proof engine. Pinned revision of libtalos_voleith.
# libtalos_voleith is AGPL-3.0-only. Check licensing before redistributing.
set -eu
cd "$(dirname "$0")"
mkdir -p .deps
REV=f5cd17b2832d88313b80931714bf90f5dd6c372b
if [ ! -d .deps/vole/.git ]; then
    git clone -q --no-checkout --depth=1 https://github.com/TalosLogic/libtalos_voleith.git .deps/vole
    git -C .deps/vole fetch -q --depth=1 origin "$REV"
    git -C .deps/vole checkout -q --detach "$REV"
fi
test "$(git -C .deps/vole rev-parse HEAD)" = "$REV"
git -C .deps/vole submodule update --init --depth 1 third_party/libtalos_ichor
cmake -S .deps/vole -B .deps/build -DCMAKE_BUILD_TYPE=Release \
    -DVOLEITH_BUILD_TESTS=OFF -DVOLEITH_BUILD_EXAMPLES=OFF \
    -DVOLEITH_LEGACY_VERIFY=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON >/dev/null
cmake --build .deps/build --parallel 4 >/dev/null
cc -std=c17 -Wall -Wextra -Werror -O2 -fPIC -shared -pthread \
    -I.deps/vole/core -I.deps/vole/proof -I.deps/vole/circuits \
    -I.deps/vole/third_party/libtalos_ichor/include hdshrincs/zk/proof.c \
    .deps/build/libtalos_voleith.a .deps/build/third_party/libtalos_ichor/libtalos_ichor.a \
    -o .deps/hidden.so
echo built .deps/hidden.so
