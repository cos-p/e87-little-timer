CC ?= cc
CLANG ?= clang
WASM_LD ?= $(CURDIR)/build/lld/usr/bin/wasm-ld
WARN := -std=c99 -Wall -Wextra -Werror -pedantic
CORE := core/little_timer.c

.PHONY: all test preview serve test-wasm
all: test preview

build:
	mkdir -p build

build/test_timer: $(CORE) core/little_timer.h tests/test_timer.c | build
	$(CC) $(WARN) -O2 -Icore $(CORE) tests/test_timer.c -o $@

test: build/test_timer
	./build/test_timer

preview/timer.wasm: $(CORE) core/little_timer.h | build
	$(CLANG) --target=wasm32 -O2 -ffreestanding -fno-builtin $(WARN) -c $(CORE) -o build/timer.wasm.o
	LD_LIBRARY_PATH="$(CURDIR)/build/lld/usr/lib:$${LD_LIBRARY_PATH:-}" $(WASM_LD) --no-entry --export-all --strip-all build/timer.wasm.o -o $@

preview: preview/timer.wasm

test-wasm: preview
	node tests/test_wasm.mjs

serve: preview
	python3 -m http.server 8765 --bind 127.0.0.1 --directory preview
