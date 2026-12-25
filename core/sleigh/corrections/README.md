# Corrections of Ghidra's processor definitions

Real programs found instructions that Ghidra 12.2 describes wrongly. Each patch here corrects one kind of defect in Ghidra's SLEIGH sources. A patch refers to the files as they are in the release, below `Ghidra/Processors`. All patches can be applied together, in any order with our tool and in the order of their names with `patch -p1`.

The patches contain lines of Ghidra's sources. Ghidra is available under the Apache License 2.0, see [LICENSE](../../../third_party/ghidra/LICENSE), and so are these changes of it. The license asks a changed file to say so. A definition that was compiled with a patch has `(changed by Gutted)` behind the names of the changed sources, and `CHANGES.txt` next to the definitions lists the patches that each of them has.

## Apply them

```sh
blood build gutted.tools.sleigh.main -o build/sleigh.exe
build/sleigh.exe correct --out build/definitions <Ghidra>/Ghidra/Processors core/sleigh/corrections
```

The command compiles every definition of Ghidra, with the patches where they apply. Then it runs the tests in the patches with our emulator. It also decodes many instructions with Ghidra's definition and with the corrected one, and reports each one that differs although no patch names it. `--oracle` adds the instructions of an oracle folder to that comparison.

## Write one

A patch starts with one line that says what it does. Then come the reason and these lines, and then a unified diff.

| Line | Contents |
|---|---|
| `Manual:` | The place in the processor manual that says how it has to be |
| `Instructions:` | The first words of the instructions that may change. A `*` at the end stands for any ending. The line can come more than once. |
| `Test:` | Five cells with `\|` between them: language, bytes, text, values before, values after |

Values are hexadecimal, as in `EAX=11`. Memory is `[2000]=0100`, with the bytes in the order of their addresses, and `@TMode=1` sets a variable of the decoder's context. Where p-code only names an operation, the run stops there, and `VectorTest:2=4` checks its input number 2.

## What p-code cannot say

- A fused multiply and add rounds once. p-code has a multiplication and an addition, which round twice. This concerns x86, AArch64, ARM and RISC-V.
- The operations of p-code round to the nearest number. A program that sets another direction gets a wrong last digit from additions, multiplications and conversions to a shorter format.
- A MIPS16 jump whose delay slot depends on a context change for the next instruction decodes that slot with the old context.
