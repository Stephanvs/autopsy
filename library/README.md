# The library

Gutted reads these files when it opens a program. They say how to decode the instructions of a processor, and which processor a file is for. `gut` looks for this folder in `GUT_LIBRARY`, then beside its own executable, one level above that, and in the current folder.

| File | Contents |
|---|---|
| [`Processors/`](Processors) | The processor definitions of Ghidra |
| [`languages.tsv`](languages.tsv) | The id of every language, and the file that describes it |
| [`machines.tsv`](machines.tsv) | The language for each machine number that a file can have |

## Where the definitions come from

`Processors/` holds unmodified files from [Ghidra](https://github.com/NationalSecurityAgency/ghidra) 12.2, public release, in the places where the folder `Ghidra/Processors` of the release has them. Ghidra is available under the Apache License 2.0, see [LICENSE](LICENSE).

| File | Contents |
|---|---|
| `*.sla` | A processor definition that Ghidra compiled from its SLEIGH sources |
| `*.pspec` | Settings of a processor, such as the default context |
| `*.cspec` | The calling conventions and type sizes of a compiler |
| `*.ldefs` | The languages of a processor family, and the files that each of them uses |
| `*.opinion` | The languages for the machine numbers in executable files |
| `patterns/*.xml` | Bytes that functions often start with |

The two tables are made from the `.ldefs` and `.opinion` files, so that opening a program does not have to read all of them. A test checks that they fit.

## Update the definitions

Install the new Ghidra release, then run this with its `Processors` folder:

```sh
blood run gutted.tools.library.main -- <Ghidra's Processors folder>
```

Change the version in this file, run `blood test`, and commit everything together.
