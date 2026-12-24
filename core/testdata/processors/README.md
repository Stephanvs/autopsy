# Expected results of the processor engine

Ghidra 12.2 decoded these instructions from random bytes at address 0x1000, with the default context of each language.

- `random/<language>.tsv` has the bytes, the length, the text and the p-code. A length of 0 means that Ghidra refused the bytes.
- `facts/<language>.tsv` has the bytes, the kind of flow, the address after the instruction, the targets, the bits of the opcode, and then the type and the bits of each operand.

The rows for the JVM are `tableswitch` and `lookupswitch` instructions with 1 to 63 entries, because random bytes do not form such long instructions. All other rows are a selection from larger files. This command writes them again:

```bash
blood run autopsy.tools.oracle.main -- <Ghidra's Processors folder> <folder with the larger files> --sample core/testdata/processors
```
