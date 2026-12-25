# Programs with debug information

These programs come from `samples/src/data_types.c` and from `plain.cpp` in this folder. The tests compare what `gutted.debuginfo` reads with values worked out by hand from these two sources.

| File | What it is |
|---|---|
| `<source>-<processor>-v<version of DWARF>-<optimization>` | An ELF file with only its debug sections, as `llvm-objcopy --only-keep-debug` leaves it |
| `split` | `plain.cpp`, compiled with `-gsplit-dwarf` |
| `split.dwo`, `split.dwp` | The rest of the debug information of `split`, and the package that `llvm-dwp` makes of it |
| `samples.pdb` | The PDB of a Windows program from both sources, which LLD linked |

Clang 23.1.7 compiled them, except for the MIPS program, which Clang 22.1.8 in Zig compiled. The folder of the sources is `/src`, or a text of the same length as the real folder.
