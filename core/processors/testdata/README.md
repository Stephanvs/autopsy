# Expected results of the processor engine

Ghidra 12.2 decoded all of these instructions. The tests decode them with the definitions in `library`, some of which are corrected. So a row can have two kinds of differences from what Ghidra says:

- A corrected instruction has what is right in place of Ghidra's answer. The last cell of its row is `corrected by` and the name of the patch in `library/corrections`.
- The numbers of temporaries and of named operations can be others. The tests ignore these numbers as long as they correspond one to one.

- `random/<language>.tsv` has the bytes, the length, the text and the p-code of single instructions at address 0x1000, with the default context. A length of 0 means that Ghidra refused the bytes.
- `facts/<language>.tsv` has the bytes, the kind of flow, the address after the instruction, the targets, the bits of the opcode, and then the type and the bits of each operand.
- `programs/<language>/` has instructions that follow each other in memory, with the context flowing from one to the next. `instructions.tsv` has the address, the bytes and the text, and `pcode.tsv` has the operations.
- `flow_flags.tsv` has the flow type that Ghidra gives to each combination of the flags in its `SleighInstructionPrototype`.

Most rows in `random` and `facts` are a selection from larger files. This command writes them again:

```bash
blood run gutted.tools.oracle.main -- library/Processors <folder with the larger files> --sample core/processors/testdata
```

The other rows show something that the selection does not have. The JVM has `tableswitch` and `lookupswitch` with 1 to 63 entries, the 8048 has a default context that depends on the address, and the MSP430 has `SWPB @R9`. The programs are cut from longer runs of random bytes, at places with calls, skips, loops and conditional blocks.
