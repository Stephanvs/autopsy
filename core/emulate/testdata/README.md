# Expected results of the emulator

Ghidra 12.2 ran all of these instructions in its p-code emulator, one at a time and at address 0x1000. A row that ends in `corrected by` and the name of a patch in `library/corrections` has what is right instead, because Ghidra's definition of the instruction is wrong.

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
