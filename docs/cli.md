# The command line

This is the plan for the `autopsy` command. The table under [What exists today](#what-exists-today) says how far it is.

## What it looks like

```sh
autopsy open crackme                        # make a project and analyze the file
autopsy list functions
autopsy decompile check_key
autopsy rename function_401136 check_key
autopsy show check_key                      # everything known there, and who says so
autopsy undo
```

A command reads as a sentence: a verb, what it is about, and a place. A place is a name such as `main`, an address such as `0x401000`, or a generated name such as `function_401000`. The same three forms work in every command.

## Projects

`autopsy open FILE` makes a folder beside the file, `FILE.autopsy`. The folder holds a copy of the file and a journal of what people changed. Everything else in it can be worked out again.

A command uses the project in the current folder. If the folder has more than one project, the command lists them and stops, and `--project NAME` chooses. There is no hidden current project.

Every change is on disk before the command says that it is done. `autopsy undo` therefore works on a change that another process made yesterday.

## Commands

The first group makes Autopsy useful for reading a program. Each later group opens another area of the [feature index](README.md).

| Command | What it does | Area |
|---|---|---|
| **Read a program** | | |
| `identify FILE...` | Say which format each file has | [loading](loading/README.md) |
| `open FILE` | Make a project, load the file and analyze it | [loading](loading/README.md) |
| `list KIND` | List functions, strings, imports, exports, regions, symbols, types or problems | [symbols](symbols/README.md), [search](search/README.md) |
| `show PLACE` | Say what is known at a place, and who says it | [disassembly](disassembly/README.md) |
| `disassemble PLACE` | Print instructions and data | [processors](processors/README.md), [disassembly](disassembly/README.md) |
| `decompile FUNCTION` | Print a function as pseudocode | [decompiler](decompiler/README.md) |
| `references PLACE` | List what uses a place, or what a place uses | [search](search/README.md) |
| `find bytes`, `find text`, `find instruction`, `find number` | Search the whole program | [search](search/README.md) |
| **Change what is known** | | |
| `rename`, `retype`, `comment`, `tag` | Give a place a name, a type, a comment or a tag | [types](types/README.md), [symbols](symbols/README.md) |
| `define KIND PLACE`, `remove KIND PLACE` | Say that a function, code or data is there, or is not | [disassembly](disassembly/README.md) |
| `patch PLACE BYTES` | Change bytes, or assemble an instruction in place | [disassembly](disassembly/README.md) |
| `undo`, `redo`, `history` | Take back a change, make it again, list all of them | [collaboration](collaboration/README.md) |
| `analyze` | Run an analysis again, or choose which ones run | [analysis](analysis/README.md) |
| **Use other knowledge** | | |
| `import types FILE`, `import symbols FILE` | Read a C header, a type library, a PDB or DWARF data | [types](types/README.md), [symbols](symbols/README.md) |
| `signatures make`, `signatures apply` | Recognize the functions of known libraries | [signatures](signatures/README.md) |
| `compare OTHER` | Match the functions of two versions, and carry names over | [comparison](comparison/README.md) |
| `merge OTHER` | Join the work of two people on one file | [collaboration](collaboration/README.md) |
| **Take it further** | | |
| `graph KIND PLACE` | Write a call graph, a flow graph or a reference graph as DOT, SVG or JSON | [graphs](graphs/README.md) |
| `export KIND` | Write a listing, C code, a header, the patched program or the whole project | [loading](loading/README.md) |
| `emulate FUNCTION` | Run code without the machine it was made for | [emulation](emulation/README.md) |
| `debug PROGRAM` | Run a program, or attach to one, with the same names and types | [debugging](debugging/README.md) |
| `unpack`, `triage` | Look into packed and hostile files | [malware](malware/README.md) |
| `run SCRIPT` | Run a script against a project | [scripting](scripting/README.md) |
| `serve` | Offer the same requests to AI agents over MCP | [assistants](assistants/README.md) |

Recovery that depends on the source language, such as C++ classes or Go types, has no command of its own. It runs as part of `analyze` and shows up in the other commands. The [languages](languages/README.md) area describes it.

## Output

Without options, a command prints text for a person. `--json` prints the same answer for a program. Long lists stop after 1,000 rows and say how to continue.

| Exit code | Meaning |
|---|---|
| 0 | The command did what it says. |
| 1 | The request failed. The message says why and what to do. |
| 2 | The command line itself was wrong. |

A damaged file is not a failure. The command answers with what it could read, and `autopsy list problems` says what is wrong with the rest.

## How it stays small

The library has one type for everything that a front end can ask, `Request`, and one for what comes back, `Answer`. Blood derives both the command line parser and the JSON format from `Request`. The command does four things:

1. It turns the words into a `Request`.
2. It hands the library the bytes of the project.
3. It writes the new line of the journal, if there is one.
4. It prints the `Answer`.

The MCP server reads the same `Request` from a message, and a graphical interface makes one from a click. A command that exists in one of them exists in all three, with the same words in its error messages.

## What exists today

| Command | State |
|---|---|
| `identify` | Works |
| Everything else | Planned |
