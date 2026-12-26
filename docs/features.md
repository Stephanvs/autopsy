# Feature scoreboard

<!-- Generated from the feature tables. Run `blood run gutted.tools.index.main -- --write` to update it. -->

This page counts the features of Ghidra and IDA Pro, and how many of them Gutted has. Gutted has
the same capabilities as both tools when every feature is done.

## By area

Each area links to an explanation. Each total links to the table of features.

| Area | Features | In both | Ghidra only | IDA Pro only | Done | Partial |
|---|---:|---:|---:|---:|---:|---:|
| [Analysis](analysis/README.md) | [116](analysis/features.tsv) | 99 | 10 | 7 | 8 | 41 |
| [Assistants](assistants/README.md) | [144](assistants/features.tsv) | 0 | 9 | 135 | 0 | 0 |
| [Collaboration](collaboration/README.md) | [239](collaboration/features.tsv) | 121 | 44 | 74 | 0 | 0 |
| [Comparison](comparison/README.md) | [127](comparison/features.tsv) | 25 | 80 | 22 | 17 | 18 |
| [Debugging](debugging/README.md) | [293](debugging/features.tsv) | 148 | 70 | 75 | 0 | 0 |
| [Decompiler](decompiler/README.md) | [317](decompiler/features.tsv) | 207 | 31 | 79 | 77 | 56 |
| [Disassembly](disassembly/README.md) | [202](disassembly/features.tsv) | 132 | 45 | 25 | 16 | 13 |
| [Emulation](emulation/README.md) | [149](emulation/features.tsv) | 57 | 53 | 39 | 6 | 3 |
| [Graphs](graphs/README.md) | [202](graphs/features.tsv) | 99 | 64 | 39 | 43 | 43 |
| [Interface](interface/README.md) | [162](interface/features.tsv) | 98 | 43 | 21 | 74 | 11 |
| [Languages and runtimes](languages/README.md) | [175](languages/features.tsv) | 94 | 23 | 58 | 0 | 0 |
| [Loading](loading/README.md) | [376](loading/features.tsv) | 167 | 102 | 107 | 31 | 21 |
| [Malware](malware/README.md) | [90](malware/features.tsv) | 6 | 2 | 82 | 0 | 0 |
| [Processors](processors/README.md) | [314](processors/features.tsv) | 142 | 74 | 98 | 22 | 135 |
| [Scripting and extensions](scripting/README.md) | [256](scripting/features.tsv) | 169 | 47 | 40 | 0 | 0 |
| [Search and navigation](search/README.md) | [159](search/features.tsv) | 83 | 67 | 9 | 70 | 17 |
| [Signatures](signatures/README.md) | [184](signatures/features.tsv) | 77 | 52 | 55 | 0 | 0 |
| [Symbols](symbols/README.md) | [193](symbols/features.tsv) | 96 | 64 | 33 | 21 | 25 |
| [Types](types/README.md) | [252](types/features.tsv) | 147 | 51 | 54 | 27 | 36 |
| **Total** | 3950 | 1967 | 931 | 1052 | 412 | 419 |

## By layer

The layer is the lowest part of Gutted that has to implement the feature.

| Layer | Features | In both | Ghidra only | IDA Pro only | Done | Partial |
|---|---:|---:|---:|---:|---:|---:|
| Core library | 3262 | 1679 | 779 | 804 | 338 | 385 |
| Command line | 78 | 34 | 17 | 27 | 1 | 4 |
| Graphical interface | 414 | 219 | 113 | 82 | 73 | 30 |
| Server or network service | 196 | 35 | 22 | 139 | 0 | 0 |
