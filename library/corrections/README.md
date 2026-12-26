# Corrections of Ghidra's processor definitions

Real programs found instructions that Ghidra 12.2 describes wrongly. Each patch here corrects one kind of defect in Ghidra's SLEIGH sources. A patch refers to the files as they are in the release, below `Ghidra/Processors`. Our tool applies them in any order, and `patch -p1` in the order of their names.

The patches contain lines of Ghidra's sources. Ghidra is available under the Apache License 2.0, see [LICENSE](../LICENSE), and so are these changes of it. The license asks a changed file to say so. A definition that was compiled with a patch has `(changed by Gutted)` behind the names of the changed sources, and [`CHANGES.txt`](../CHANGES.txt) lists the patches that each of them has.

## Try them

```sh
blood run gutted.tools.sleigh.main -- correct <Ghidra's Processors folder> library/corrections
```

The command compiles the definitions that a patch changes, and runs the tests in the patches with our emulator. It also decodes many instructions with Ghidra's definition and with the corrected one, and reports each one that differs although no patch names it. `--oracle` adds the instructions of an oracle folder to that comparison. It writes no files. [Update the library](../README.md#update-the-library) when it finds nothing wrong.

## x86 bit scans

When the source of `BSF` or `BSR` is zero, [Gutted follows AMD's convention](x86-bit-scan.patch). The instruction sets the zero flag and leaves the destination unchanged. This includes the upper half of a 64-bit register when the operand is 32 bits wide. Intel specifies an undefined destination for zero input.

Clang uses this behavior for some optimized bit counts. For example, it can load 63 into `EAX`, scan a 32-bit value with `BSR`, then XOR `EAX` with 31. Preserving 63 for a zero input gives the expected 32 leading zeros.

## Check AArch64 vector instructions

Run this from the repository root with Python 3.10 or later, Clang and llvm-objdump on the path.

```sh
blood build gutted.tools.sleigh.main -o build/sleigh
python tools/sleigh_neon.py build/sleigh
```

The script checks the definitions in the library. Rebuild them first after changing a patch.
It compares operand text with LLVM for Armv8.6-A, including FP16, FP16FML, BF16 and I8MM.
An encoding that only LLVM decodes counts as a difference. The script also assembles examples
and checks register results for rounded shifts, pairwise sums, multiply-accumulates and indexed
dot products. Use `--seed` to change the random sample or `--samples 0` to run just the assembled cases.

## Write one

A patch starts with one line that says what it does. Then come the reason and these lines, and then a unified diff.

| Line | Contents |
|---|---|
| `Manual:` | The place in the processor manual that says how it has to be |
| `Instructions:` | The first words of the instructions that may change. A `*` at the end stands for any ending. The line can come more than once. |
| `Test:` | Five cells with `\|` between them: language, bytes, text, values before, values after |

Leave both value cells empty to check only the text of an instruction.

Values are hexadecimal, as in `EAX=11`. Memory is `[2000]=0100`, with the bytes in the order of their addresses, and `@TMode=1` sets a variable of the decoder's context. Where p-code only names an operation, the run stops there, and `VectorTest:2=4` checks its input number 2.

## What p-code cannot say

- A fused multiply and add rounds once. p-code has a multiplication and an addition, which round twice. This concerns x86, AArch64, ARM and RISC-V.
- The operations of p-code round to the nearest number. A program that sets another direction gets a wrong last digit from additions, multiplications and conversions to a shorter format.
- A MIPS16 jump whose delay slot depends on a context change for the next instruction decodes that slot with the old context.
