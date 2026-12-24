# Processor definitions from Ghidra

These files come from [Ghidra](https://github.com/NationalSecurityAgency/ghidra) 12.2, public release. They are unmodified copies from the folder `Ghidra/Processors` of the release, and they keep their place below it. Ghidra is available under the Apache License 2.0, see [LICENSE](LICENSE).

| File | Contents |
|---|---|
| `*.sla` | A processor definition that Ghidra compiled from its SLEIGH sources |
| `*.pspec` | Settings of a processor, such as the default context |
| `*.ldefs` | The languages of a processor family, and the files that each of them uses |

The tests of the core library decode instructions with these definitions. The folder has only the definitions that the tests need, so some languages in the `.ldefs` files have no `.sla` file here.
