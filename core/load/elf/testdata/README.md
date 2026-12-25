# Object files with the bytes of a linker

`objects.c` has one of each kind of reference that a compiler makes. Each `.o` file is that source for one processor, compiled with the clang of Zig 0.17.1:

```sh
zig clang --target=$TARGET -ffreestanding -fno-pic -Os -fno-asynchronous-unwind-tables -fno-ident -c objects.c
```

Each `.tsv` file has an address and the bytes there, for every place that a relocation changes. They come from `ld.lld` 23.1.7, not from Gutted. The linker got the addresses that Gutted chooses for the sections, and 0 for each symbol of another file.

`places.o` is `places.c` for x86-64, compiled the same way with `-fcommon`. `module.o` is `module.c` for x86-64.
