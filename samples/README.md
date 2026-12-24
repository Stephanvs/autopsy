# Sample programs

These programs are small enough to read in a few minutes. Use them to try Autopsy on a file whose source you know, and to test it.

## Programs

| Program | What it is for |
|---|---|
| [`hello.c`](src/hello.c) | One string and one call into the C library. Start here. |
| [`control_flow.c`](src/control_flow.c) | One function for each shape of control flow: `if` chains, three kinds of `switch`, loops, early exits, recursion, and a cleanup path that uses `goto`. |
| [`data_types.c`](src/data_types.c) | One function for each kind of data: structures with padding, a linked list, a union, bit fields, floating point, function pointers, a matrix, and division by constants. |
| [`crackme.c`](src/crackme.c) | A puzzle. The program accepts some keys and refuses others. Find one that it accepts without reading the source. |
| [`shapes.cpp`](src/shapes.cpp) | C++ classes, virtual calls, run-time type information, a template and exceptions. It has no compiled version in the repository yet. |

## Compiled versions

`bin/` holds the C programs compiled for ten systems. Each folder is named after the system and the processor, such as `linux-aarch64`. The end of the file name is the optimization level:

- `O2` is optimized and has no symbols, which is what most released software looks like.
- `O0` is not optimized. The Linux and macOS files also export the names of their functions, so you can compare the output with the source.

The compiled files are in Git because expected results belong to their exact bytes. Another compiler version emits other code.

## Rebuild the compiled versions

You need Blood and [Zig](https://ziglang.org/download/). `tools/samples.blood` names the exact Zig version and refuses to run with another one.

```sh
blood run autopsy.tools.samples.main
```

To check that the files in `bin/` match `bin/SHA256SUMS` without compiling anything:

```sh
blood run autopsy.tools.samples.main -- --check
```

## Add a program

1. Put the source in `src/`. Give each function one thing to demonstrate, and say what it is in a comment.
2. Add the program to `builds` in [`tools/samples.blood`](../tools/samples.blood).
3. Rebuild, then commit the source, the compiled files and `SHA256SUMS` together.

Do not add malware, or a program that you do not have the right to publish.
