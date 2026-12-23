#!/bin/bash
# The linker for the WebAssembly build. The browser provides the js_* functions, so names that are missing here are fine.
# (Not in host/package.blood: there it would reach the native linker too, and break the native tests.)
exec "${WASM_LD:-wasm-ld}" "$@" --allow-undefined
