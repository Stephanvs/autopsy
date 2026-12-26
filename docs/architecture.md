# How Gutted is built

This page explains the design of the core library and why it looks this way. The design is a plan with a tested prototype behind it. The code moves into `core/` piece by piece.

## A program is bytes and a stack of layers

Many authors say things about the same bytes. The file has headers and symbols. A dozen analyses add functions, types and names. People correct them. The authors disagree, change their minds, and run again.

Gutted gives each author a layer of its own. A layer holds everything that one author says: regions, code and data, names, functions, prototypes, references, comments, types, problems. Only its author writes it. When someone asks for a fact, the strongest layer that has a word on it answers.

| Strength | Who |
|---|---|
| Stated | A person |
| Suggested | An AI assistant |
| Derived | An analysis |
| Loaded | The file itself |
| Guess | A scan that speculates |

Several hard problems become easy this way:

- **Where does this name come from?** From the layer that it is in.
- **Can an analysis overwrite my work?** No. It writes another layer, and mine is stronger.
- **What if I delete a function that the analysis finds again?** My layer says that there is no function, and that word also wins.
- **What happens when an analysis runs again?** Its old words go and its new ones come. Nothing else moves.

A fact is the smallest thing that a person can decide by itself. The name of a variable and its type are two facts, so a person who renames a variable keeps the type that the analysis found.

The usual design is one table that everyone writes, with the source on each row. Every write then has to compare ranks, the fact that lost is gone, and undo has to restore what others wrote.

## An address has a space

Most programs have one memory. Some processors have separate memories for code and data, and firmware can load different code at the same address at different times. An address therefore says which space it is in and where. External symbols have a space too, so a reference can point at a function that is not in the file.

## What people do is a journal

A person's layer is worked out from a journal, a list of the changes that they made. Undo is another line in the journal. Opening a project, undoing, redoing and merging all do the same thing: they work out the layer again and look at what is different.

The journal is the only thing that has to be saved, because everything else can be worked out from the file. It is text with one change on each line, so Git can store it and show it.

## An analysis reads the program and returns a draft

An analysis is a function. It gets one unit of work, usually a function, and returns what it has to say about it. It cannot write to the program, open a file or start a thread, and the compiler checks that.

An analysis reads the program through a lens. The lens writes down everything that the analysis looked at. When one of those facts changes, the engine runs the unit again. The author of an analysis does not have to think about it, and cannot forget it.

An engine runs the analyses in rounds. The units of a round run in parallel and all read the same program. Then the engine writes their drafts in a fixed order. The facts that changed wake further units, and the engine stops when nothing is left to do. So the result does not depend on the number of threads, and an edit causes only the work that it calls for.

When a unit runs again, its new words replace its old ones. What it no longer says is gone.

## From bytes to pseudocode

```text
bytes -> instructions -> p-code -> values -> types -> pseudocode
```

One engine decodes every processor. It reads the processor definitions that Ghidra publishes under the Apache 2.0 license and turns machine code into p-code, a small language with the same few operations for every processor. Everything after that step works for all of them.

Each step keeps the address that a piece came from. A click on a variable in the pseudocode therefore leads back to the instructions behind it, and to the fact that a new name changes.

## The library has no access to anything

Every package under `core/` declares no capabilities, and the Blood compiler refuses code that needs one. The library cannot open files, use the network or start programs. It asks for processor definitions and type libraries by name, and the front end hands over bytes. People open hostile files with a tool like this one, so this border matters.

A damaged file never stops the library. A loader has no way to fail. It says what it could read, and problems are facts like any other.

## Front ends share one language

`Request` is one type with a case for each thing that a front end can ask. The [command line](cli.md) reads it from words, and the MCP server reads it from JSON. An answer is a table, a page of text or a short message. A front end draws those three and needs to know nothing about the request.

AI assistants get a journal and a layer of their own. A person sees their suggestions, and accepting one copies it into the person's journal.

## Packages

| Package | What it owns |
|---|---|
| `gutted.model` | Facts, layers, the journal, problems, printed text |
| `gutted.ir` | One function as operations on values |
| `gutted.pcode` | Address spaces, values and the operations of p-code |
| `gutted.processors` | Processor definitions, decoding, and what each instruction does |
| `gutted.demangle` | Names that compilers encode, as text and as parts |
| `gutted.graph` | Graphs of any kind: algorithms, layouts, groups, and files that other tools read |
| `gutted.load` | File formats |
| `gutted.analysis` | The engine and the analyses |
| `gutted.decompile` | The way from p-code to pseudocode |
| `gutted` | What front ends use: sessions, requests, answers |
| `gutted.host` | What all front ends need from the system: project folders, the library folder, threads |
| `gutted.cli` | The command |

Other areas get a package when their work starts. A package may only use the ones that it declares, and the compiler refuses the rest. That lets people work on different areas at the same time.
