# The library

Gutted reads these files when it opens a program. They say how to decode the instructions of a processor, and which processor a file is for. `gut` looks for this folder in `GUT_LIBRARY`, then beside its own executable, one level above that, and in the current folder.

| File | Contents |
|---|---|
| [`Processors/`](Processors) | The processor definitions of Ghidra, some of them corrected, and our own |
| [`corrections/`](corrections) | Our changes of Ghidra's definitions |
| [`CHANGES.txt`](CHANGES.txt) | Which definitions differ from Ghidra's, and through which corrections |
| [`files.tsv`](files.tsv) | The hash of every file that comes from Ghidra or is made from its sources |
| [`languages.tsv`](languages.tsv) | The id of every language, and the file that describes it |
| [`machines.tsv`](machines.tsv) | The language for each machine number that a file can have |
| [`gutted.opinion`](gutted.opinion) | Our lines for `machines.tsv`, in the format of Ghidra's `.opinion` files |
| [`functions.tsv`](functions.tsv) | Functions of well-known libraries: whether they return, and which of their arguments are functions |

## Where the definitions come from

`Processors/` holds files from [Ghidra](https://github.com/NationalSecurityAgency/ghidra) 12.2, public release, in the places where the folder `Ghidra/Processors` of the release has them. Ghidra is available under the Apache License 2.0, see [LICENSE](LICENSE).

The files are as Ghidra ships them, except for the `.sla` files that [`CHANGES.txt`](CHANGES.txt) names. Some instructions are wrong in Ghidra's definitions. For these we change the sources, as [`corrections/`](corrections) says, and compile them with our own compiler. Such a file has `(changed by Gutted)` behind the names of the sources that changed.

A folder with a `.slaspec` file is a processor that Ghidra does not have, such as [`SM83`](Processors/SM83). We wrote its definition, and it is under the license of Gutted. Its `tests.txt` says what single instructions have to do.

| File | Contents |
|---|---|
| `*.sla` | A processor definition, compiled from SLEIGH sources |
| `*.slaspec` | The SLEIGH source of a definition that is our own |
| `*.pspec` | Settings of a processor, such as the default context |
| `*.cspec` | The calling conventions and type sizes of a compiler |
| `*.ldefs` | The languages of a processor family, and the files that each of them uses |
| `*.opinion` | The languages for the machine numbers in executable files |
| `patterns/*.xml` | Bytes that functions often start with |

`languages.tsv` and `machines.tsv` are made from the `.ldefs` and `.opinion` files, so that opening a program does not have to read all of them. The last column of `machines.tsv` says whether Ghidra or Gutted has the line. Ghidra's come first, and the tool stops when one of ours adds nothing any more. A test checks that they fit.

## Add a function

`functions.tsv` is written by hand, from the documentation of the libraries, and sorted by name. `returns` is `no` for a function that never comes back to its caller. `functions` lists the arguments that are functions, counted from 0. A name behind the number is the name that such a function always has, as `main` is the first argument of `__libc_start_main`. That function counts as one that returns, although it ends the program: the start code of every system has real instructions behind the call.

## Update the library

One command makes everything here except this file, `functions.tsv`, `gutted.opinion`, the corrections, and the sources of our own processors:

```sh
blood run gutted.tools.library.main -- <Ghidra's Processors folder>
```

Run it after you installed a new Ghidra release or changed a correction. A correction refers to lines of Ghidra's sources, so the command stops at one that does not fit a new release. After an update, change the version in this file, run `blood test`, and commit everything together.

Without the folder, the command leaves the files from Ghidra alone. It compiles our own processors and writes the tables again, which is all that a new processor needs. With `--check`, it writes nothing and lists what differs. A test does the same:

- A file from Ghidra has to have its hash in `files.tsv`.
- A corrected definition has to be from the corrections as they are now, and it has to pass their tests.
- Our own definitions have to be what their sources compile to.

What the test cannot notice is a compiler that would make something else of a corrected definition today. That needs Ghidra's sources: `--check <Ghidra's Processors folder>` makes the whole library again and compares every byte.
