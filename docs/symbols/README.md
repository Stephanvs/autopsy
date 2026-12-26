# Symbols

A symbol ties a name to an address. This area covers names, the scopes that hold them, and every source that can supply them: the symbol table of a file, its imports and exports, debug information, and encoded C++ names. It answers the question "what did the authors call this, and which line of source code did it come from?" A program with good symbols reads almost like its source. A program without them starts as thousands of numbered functions.

## Browse the symbol table

From the repository root, open the control flow sample. Find the most referenced functions, check the imports whose names start with `p`, then compare the count of primary names with `gut overview`. If you already have other projects here, add `--project control_flow-O0` before each command after `open`.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut symbols --kind function --sort references --descending --limit 5
gut symbols --kind function --sort references --descending --limit 5 --after 5
gut symbols --kind import --name p --match prefix
gut symbols --name gcd --match exact --origin elf
gut symbols --property primary --count
gut overview
```

Each row gives the address, name, kind, origin, scope, number of incoming references, primary or alias status and an `export` mark when present. Scope shows a known import library or the qualifier in a name such as `math::divisor`. It stays blank when neither is available. The reference count follows `gut references`, including uses through a jump stub. Names at the same address share that count. For example, `_start` and `entry` name the same place in this sample.

Use `gut --json symbols` for the table with column names and links to the underlying facts. `gut list names` still gives just the address and primary name. The symbol table includes each visible spelling once per address, including aliases and weaker names still visible after a rename. It omits generated fallback names, parameters and local variables.

- `--name TEXT` searches the full stored spelling. `--match` accepts `contains` (the default), `prefix` or `exact`. Add `--ignore-case` for ASCII letters. Regular expressions are not supported.
- `--kind` accepts `function`, `data`, `label`, `import` or `section`. An exported function still matches `--kind function`.
- `--origin` accepts the author shown in a row, such as `elf`, `pe`, `debug`, `assistant` or `person`. Use `loader` for file loaders or `analysis` for analysis passes.
- `--property` accepts `primary`, `alias`, `export`, `referenced`, `unreferenced`, `outside` or `entry`. The last two select addresses outside mapped regions and the program entry reported by `gut overview`, respectively.
- `--sort` accepts `address` (the default), `name`, `kind`, `origin` or `references`. Add `--descending` to reverse the chosen order. Sorts other than address accept up to one million matches.
- `--count` counts all matches. For pages, use `--limit` from 1 to 1000 and pass the returned `more` value to `--after` with the same filters and order. The cursor counts matching rows, so a page can end between two names at one address. Start again after changing the project.

## Follow a rename

After opening the control flow sample, try a rename and look up its former spelling.

```sh
gut rename gcd greatest_divisor
gut search-old-names gcd
gut name-history greatest_divisor
gut undo
gut name-history gcd
```

`name-history` follows changes to the visible primary symbol at an address, including removals, undo and redo. Edits to aliases and local variables are outside this history. The initial name comes from the current underlying program layers because journal entries store the new spelling. `search-old-names` matches a former spelling exactly, including case, and excludes addresses that currently use that spelling. Both commands support `--limit` and `--after`.

## Use debug information

When opening a program, Gutted reads embedded DWARF and looks for matching debug files beside the program. You can supply a local file with `gut import symbols FILE`. Supported companions include PDB, separate ELF debug files and split DWARF in `.dwo` or `.dwp` files. The project saves a copy of each accepted file. Symbol lookup works offline.

Try the [debug fixture](../../core/debuginfo/testdata/README.md) built from `data_types.c`. It contains the debug sections only. From the repository root, with `gut` on your path, inspect the compiler's type and line records.

```sh
gut open core/debuginfo/testdata/data_types-x86_64-v5-O0
gut --project data_types-x86_64-v5-O0 show push
gut --project data_types-x86_64-v5-O0 show type specimen
gut --project data_types-x86_64-v5-O0 show data_types.c:49
```

To disassemble or decompile a function you need the program bytes. Open the matching executable and supply the debug file if Gutted did not find it automatically. `gut disassemble FUNCTION --source` shows the recorded paths and line numbers. Gutted does not open the source paths inside a program. User edits take precedence over names from the compiler. Optimized locals and inline ranges can be incomplete. Mach-O dSYM bundles and network symbol servers are still planned.

## What it covers

The full list is in [features.tsv](features.tsv), and [sources.tsv](sources.tsv) shows the evidence for each row. The main groups are these.

- **Names.** People add, change and remove names. The engine generates a name for each referenced address that has none, and it records who chose each name.
- **Namespaces and lists.** Scopes hold names that belong together. Tables and trees let a person filter thousands of names by kind, origin or text.
- **Imports, exports and external libraries.** A program names the functions that it takes from other modules and the ones that it offers. Some imports have only a number, called an ordinal, and need a lookup table.
- **Symbol files.** Map files, module definition files, DBG files, Borland TDS files, kernel symbol lists, and plain text lists hold names apart from the program.
- **DWARF and PDB.** These two formats describe functions, types, variables and source lines. The debug data is often in a separate file, so finding that file is half of the work.
- **Demangling.** C++, Rust, Swift and other compilers encode scopes and parameter types into names. A demangler decodes them.
- **Source mapping.** Line tables connect each address to a file and a line.

## How Ghidra does it

Ghidra keeps a symbol table in the program database. A symbol has a name, an address, a parent namespace, a type and a source. The source is one of user defined, imported, analysis or default. An address can have several labels, and exactly one of them is primary. The primary label stands for the address in operands. A label can also be pinned, so it stays in place when the image base changes.

Namespaces are symbols too. Functions, classes, external libraries and plain namespaces can all be parents, and parameters and local variables live under their function. The Symbol Tree shows this hierarchy. The Symbol Table shows the same data as a flat list with filters.

Each library that a program imports from is an external namespace. It can point to another program in the same project, and then references lead into that program. ELF files do not say which library supplies an import. The External Symbol Resolver analyzer searches the linked libraries in order and takes the first match.

Ghidra has two PDB readers. PDB Universal runs on every platform. The older MSDIA reader calls a native Windows program that writes XML, and Ghidra can apply that XML on any system. A search configuration lists local folders and symbol servers, and marks each server as trusted or untrusted.

The DWARF analyzer reads ELF, Mach-O and PE files. It can follow a debug link, a build ID or a debuginfod server to a separate file. Its options control types, functions, local variables, line numbers and several kinds of comments.

Demanglers run as analyzers. They create a new primary symbol for the decoded name and place it in the matching namespace. They can also apply the parameter types and the calling convention. The GNU demangler is a native program in two versions, because the newer one dropped several old name schemes. It has a time limit, since some crafted names never finish.

Source files and source map entries are records in the program. An entry holds a file, a line, a base address and a length. Two entries with a length must cover the same range or not overlap at all.

## How IDA does it

IDA treats a name as a property of an address. The listing shows other names at the same address as comments. A name can be local to a function, public, weak, autogenerated, or hidden from the name list. An address without a name gets a dummy name, such as `sub_`, `loc_` or `dword_` with an address. The user can choose between eleven formats for the address part.

IDA documents no namespace tree. A qualified name such as `A::B::C` is one string. To sort names, a person makes folders in the Functions, Names and Imports views. The folders do not change the names.

The biggest difference from Ghidra is the treatment of encoded names. In IDA, demangling is a display choice. The listing shows the decoded name in place of the encoded one, or as a comment, or not at all. It uses a short form at references and a long form at the declaration. Rules in `goodname.cfg` shorten long template names. IDA 9.5 also keeps characters from Rust, Go and Swift names as they are, and it puts unusual names in backticks.

Imports by ordinal get their names from IDS files. These also hold comments and the number of bytes that a function removes from the stack.

Debug formats are plugins with configuration files, `pdb.cfg` and `dwarf.cfg`, and with command line switches. The PDB plugin uses its own parser and can fall back to the Microsoft library. The DWARF plugin looks for companion files with a strategy like that of GDB. For very large programs it can import only the types that named functions and globals use. IDA groups functions by the source file they came from, with data from DWARF, PDB, TDS, COFF and other formats.

## What this means for Gutted

The core has to hold these facts:

- the name, address, scope, origin and flags of each symbol
- the order of preference among several names at one address
- the original encoded name next to its decoded form
- external libraries with their symbols, ordinals and linked programs
- source files, and the address ranges that map to their lines

This area depends on other areas. Loading supplies sections, symbol tables and the import directory. Types stores the structures and prototypes that debug data describes. Processors maps DWARF and PDB register numbers to real registers. Analysis uses the names and the non-returning flags. Languages builds on demangled names to recover classes.

Keep the decoded name as derived data. The encoded name is the fact, and a stored copy of its decoded form goes stale when the demangler improves. The core still needs a scope tree, because scopes make large C++ programs navigable, and a display-only approach cannot provide one.

The hard parts are these:

- **Conflicts.** The linker, the debug data, a signature and a person can all name one address. The origin of each name decides which one wins, so record it from the first day.
- **Untrusted input.** Debug data and encoded names come from the file under study. The change logs of both tools list crashes, endless loops and memory exhaustion caused by them. Every reader needs limits on size, depth and time.
- **Variable locations.** DWARF can describe one variable as pieces in registers and on the stack, and optimized code makes this common.
- **Scale.** One program can hold tens of millions of DWARF records. Load types on demand.
- **Network access.** A lookup tells a server which file somebody studies. Keep it off until a person turns it on.

A sensible order is:

1. The symbol store with origins, scopes, several names per address and generated names.
2. Names, imports and exports from the file itself, with ordinal lookup.
3. The Itanium and Microsoft demanglers, then Rust and Swift.
4. DWARF for functions, types, prototypes and lines, then variable locations.
5. The PDB reader with the same outputs.
6. The search for separate debug files, first local and then over the network.
7. The older formats and the rare name schemes, one at a time.

## Terms

- **Build ID.** A hash that the linker stores in a program and in its debug file, so the two can be matched.
- **Demangling.** The decoding of a compiler-made name into a readable one. Mangling is the encoding.
- **DWARF.** The debug format that GCC, Clang and many other compilers write.
- **Entry point.** An address where execution can enter from outside the program.
- **GUID and age.** The identifier and the build counter that match a PDB to its program.
- **Namespace.** A scope that contains names.
- **Ordinal.** A number that identifies an exported function in place of a name.
- **PDB.** A program database, the debug format of Microsoft compilers.
- **Symbol server.** A web server that hands out debug files by name and identifier.
- **Thunk.** A small function that only passes control to another function.
