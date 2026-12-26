# Expected results of the emulator

## Rows of Ghidra

Ghidra 12.2 ran all of the instructions in `<language>.tsv` in its p-code emulator, one at a time and at address 0x1000. A row that ends in `corrected by` and the name of a patch in `library/corrections` has what is right instead, because Ghidra's definition is wrong there.

Each row of `<language>.tsv` has the bytes, the number of the row in the larger file, the filling, the address of the next instruction, the context variables that differ from the default there, and the bytes that differ from the start. A context variable goes by its first and last bit.

Registers and memory start with bytes that `Filling` in `tools/emulate.blood` computes from the name of the space, the number of the row, and the filling:

| Filling | What it has |
|---|---|
| 0 | Random bytes |
| 1 | Bytes that are 0 or 1, as flags are |
| 2 | Numbers that arithmetic goes wrong at, such as the lowest one, infinities and NaN |
| 3 | Small numbers, which are useful shift counts |
| 4 | Finite numbers in the formats with 80 and 128 bits |

The rows are a selection from larger files. It has every operation with every size of its operands that these files have for a language, as far as 30 KB allow. This command writes it again:

```bash
blood run gutted.tools.emulate.main -- compare library/Processors <folder with the larger files> --sample core/emulate/testdata
```

## Rows for vector operations

These rows test each entry of the tables in `core/emulate/lanes`, and which NaN an operation gives. A row starts with the name of the operation in p-code, or of the instruction where p-code computes the result.

| File | Columns after the name | Where the results come from |
|---|---|---|
| `x86-vectors.tsv` | the kind of the inputs, the bytes, three results | an x86-64 processor with AVX2 and FMA |
| `aarch64-operations.tsv`, `arm-operations.tsv` | the instruction, the kind of the inputs, the inputs, three results | a second implementation from the pseudocode in the Arm Architecture Reference Manual |

`vector_input` in `core/emulate/vectors_tests.blood` computes the values of registers from the number of the result, the number of the register and the kind. Kind 16 of x86 means a result in `EAX`.

The rows of Arm have the inputs that Ghidra's definitions give an operation after the patches in `library/corrections`. `r1:8` stands for the first eight bytes of register 1, `#5:4` for a constant with four bytes, and the bytes after `=` are those for each of the three results.

## Rows for rounding and for the x87

`x86-rounding.tsv` has arithmetic in all rounding directions, and for the x87 also with a shorter precision. `x86-x87.tsv` has the functions of the x87, such as `fpatan`, and what its instructions do with NaN, infinity and 0. The results come from an x86-64 processor. The columns are the instruction, `sse` or `x87`, the bytes, the control register, three inputs, and the result.

Two kinds of rows are missing on purpose. `f2xm1` is not defined for numbers beyond 1 and -1, and the emulator stops there. The definition of `fyl2x` has two operations, so of two NaN it can choose the other one.
