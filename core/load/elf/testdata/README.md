# Object files with the bytes of a linker

`objects.c` has one of each kind of reference that a compiler makes. Each `.elf` file is that source for one processor, compiled with the clang of Zig 0.17.1:

```sh
zig clang --target=$TARGET -ffreestanding -fno-pic -Os -fno-asynchronous-unwind-tables -fno-ident -c objects.c -o $NAME.elf
```

Each `.tsv` file has an address and the bytes there, for every place that a relocation changes. They come from `ld.lld` 23.1.7, not from Gutted. The linker got the addresses that Gutted chooses for the sections, and 0 for each symbol of another file.

`places.elf` is `places.c` for x86-64, compiled the same way with `-fcommon`. `module.elf` is `module.c` for x86-64.

Each `kinds_*.elf` file has one place for every relocation type that both `ld.lld` and Gutted know, 16 bytes apart, for a symbol plus 4. An assembler wrote them with one `.reloc` directive for each type.
