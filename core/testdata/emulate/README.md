# Expected results of the emulator

## Rows of Ghidra

Ghidra 12.2 ran all of the instructions in `<language>.tsv` in its p-code emulator, one at a time and at address 0x1000.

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
blood run gutted.tools.emulate.main -- compare <Ghidra's Processors folder> <folder with the larger files> --sample core/testdata/emulate
```

## Rows for vector operations

These rows test each entry of the tables in `core/emulate/lanes`, and which NaN an operation gives. A row has the name of the operation in p-code, or of the instruction where p-code computes the result, and then:

| File | Columns | Where the results come from |
|---|---|---|
| `x86-vectors.tsv` | the kind of the inputs, the bytes, three results | an x86-64 processor with AVX2 and FMA |
| `aarch64-vectors.tsv`, `arm-vectors.tsv` | the instruction, the register with its result, the kind of the inputs, the bytes, three results | a second implementation from the pseudocode in the Arm Architecture Reference Manual |

`vector_input` in `core/emulate/vectors_tests.blood` computes the inputs from the number of the result, the number of the register and the kind. Kind 16 of x86 means a result in `EAX`.

The files leave out instructions that Ghidra's definitions give to the wrong operation. In AArch64, these are `smaxp` on 16 bytes, `sqrshrn` to 8 bytes, `uqrshrn2` to 4 words and `urhadd` on 2 words. The rows for `srhadd` have the first source as the register of the result, because the definition writes it there.
