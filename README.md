# Gutted

Gutted is a reverse engineering toolkit written in [Blood](https://github.com/anomalyco/blood). You give it a compiled program, and it shows you what the program does, without the source code.

The goal is to do everything that Ghidra and IDA Pro do. That means loading any executable, disassembling it, finding its functions and data types, and turning the machine code back into code that a person can read.

> [!NOTE]
> Gutted is at the very start. The command recognizes a dozen file formats. The library behind it can already decode machine code of the processors that Ghidra knows, but no command uses that yet. The [feature scoreboard](docs/features.md) shows what is planned and what is done.

## Try it

You need [Blood](https://github.com/anomalyco/blood#get-started) 0.0.22, which needs Clang 16 or newer.

```sh
git clone https://github.com/Stephanvs/gutted
cd gutted
blood pkg fetch
blood build gutted.cli.main -o gut
./gut identify samples/bin/linux-x86_64/crackme-O2 samples/bin/windows-x86_64/crackme-O2.exe
```

```text
samples/bin/linux-x86_64/crackme-O2: ELF
samples/bin/windows-x86_64/crackme-O2.exe: PE
```

On Windows, the same command makes `gut.exe`. Put the file in a folder on your `PATH` to call it as `gut` from anywhere.

The [sample programs](samples/README.md) are small, and their source is next to them. One of them is a puzzle.

## The plan

We listed what the toolkit has to do before we started on the engine. The [feature index](docs/README.md) names almost 4,000 distinct features of Ghidra 12.2 and IDA Pro 9.5 in 19 areas. Every row cites the plugin, the menu action or the page of documentation that it comes from, and [a program](tools/index.blood) checks that nothing in the inventory is unaccounted for.

| To do this | Areas |
|---|---|
| Get at the code | [Loading](docs/loading/README.md), [processors](docs/processors/README.md), [disassembly](docs/disassembly/README.md), [analysis](docs/analysis/README.md) |
| Make it readable | [Decompiler](docs/decompiler/README.md), [types](docs/types/README.md), [symbols](docs/symbols/README.md), [languages and runtimes](docs/languages/README.md) |
| Find your way | [Search and navigation](docs/search/README.md), [graphs](docs/graphs/README.md), [signatures](docs/signatures/README.md), [comparison](docs/comparison/README.md) |
| Watch it run | [Debugging](docs/debugging/README.md), [emulation](docs/emulation/README.md), [malware](docs/malware/README.md) |
| Extend it and share the work | [Scripting and extensions](docs/scripting/README.md), [collaboration](docs/collaboration/README.md), [assistants](docs/assistants/README.md), [interface](docs/interface/README.md) |

Each area has a page that explains how the two tools approach it, and a table of its features.

[The plan for the command line](docs/cli.md) shows how a person will use all of this. The work comes in this order:

1. Load ELF and PE files, decode x86-64, find functions, and print a listing.
2. Recover variables and types, and print pseudocode.
3. Add more file formats and processors, then the other areas.

## How it is built

One library holds all of the logic. Everything that a person or a program uses is a thin layer around it. [How Gutted is built](docs/architecture.md) explains the design.

| Part | What it is | State |
|---|---|---|
| [`core/`](core) | The library. It takes bytes and returns facts about them. | Started |
| [`cli/`](cli) | The `gut` command. | Started |
| MCP server | Lets AI agents use the library. | Planned |
| Graphical interface | For work that needs a screen full of code. | Planned |

The library cannot open files, use the network or start programs. Its package asks for no capabilities, and the Blood compiler rejects code that needs one. That matters because people point tools like this one at files that they do not trust.

## Work on Gutted

| Directory | Contents |
|---|---|
| [`core/`](core), [`cli/`](cli) | The library and the command |
| [`docs/`](docs) | The feature index, with a folder for each area |
| [`samples/`](samples) | Small programs, compiled for ten systems |
| [`tools/`](tools) | Programs that check the index, compile the samples and compare the processor engine with Ghidra |
| [`library/`](library) | Processor definitions from Ghidra with our corrections, and our own |

Before you send a change, run the checks that CI runs:

```sh
blood check
blood lint
blood test
blood run gutted.tools.index.main
```

When a feature works and a test proves it, change its `status` in `docs/<area>/features.tsv` to `done`. Then update the scoreboard with `blood run gutted.tools.index.main -- --write`.

## Ghidra and IDA Pro

Ghidra is a project of the National Security Agency, and IDA Pro is a product of Hex-Rays. Gutted is not connected to either of them.

## License

[MIT](LICENSE). The processor definitions in `library` come from Ghidra and are under the [Apache License 2.0](library/LICENSE), except for those that `library/README.md` names as our own.
