# Search and navigation

A program can hold millions of instructions, and only a few of them matter for the question at hand. This area is about reaching those few. It covers searches for bytes, text, numbers, and instructions, the references that connect one address to another, and the ways to move, mark, and select. For a person who is studying a binary, it answers two questions: "where is this?" and "who uses it?"

## What it covers

The full list is in [features.tsv](features.tsv). The rows fall into these groups:

- **Byte search.** Find a pattern in memory. The pattern can come from hex, bits, numbers, or text, and parts of it can be left open.
- **Text and number search.** Find words in the disassembly, in names, and in comments. Find a constant by its value, however the instruction encodes it.
- **Instruction search.** Turn a few instructions into a pattern that ignores the parts a compiler is free to change, such as registers and addresses. The pattern can also be copied as a byte signature.
- **Results.** Step through matches, list them all, combine them, filter them, and turn them into a selection for the next command.
- **Search and replace.** Rename many items or edit many comments at once, with a review before anything changes.
- **References.** List what refers to an address and what an address refers to. Add, change, and remove references by hand.
- **Registers and highlights.** Find where a register got its value and where that value is used. Mark every occurrence of the word under the cursor.
- **Navigation.** Go to an address, a name, an expression, or a file offset. Go back and forward through the places already visited.
- **Bookmarks, selections, and marked sets.** Remember an address, or choose a group of addresses to work on.

Some related features live in other areas. Finding strings is part of [disassembly](../disassembly/features.tsv). Finding the uses of a data type is part of [types](../types/features.tsv). Searching pseudocode and highlighting in it are part of the [decompiler](../decompiler/features.tsv) area. The list of problems that analysis found is part of [analysis](../analysis/features.tsv). Marks in the margin and on the overview bar are part of the [interface](../interface/features.tsv). Call trees and call paths are part of [graphs](../graphs/features.tsv).

## How Ghidra does it

Ghidra treats a search result as a set. **Search Memory** first converts the input to a sequence of bytes and a mask. The mask says which bits must match. All the matches go into a table, and a second search can add to that table, narrow it, or subtract from it. The table can also read its matches again and keep only those whose value went up, went down, or stayed the same. That helps when the memory belongs to a live process.

Regular expressions are the exception. They run over the bytes directly and produce no mask.

Text search has two engines. The database search looks at stored names, comments, and operands. It is fast, and it finds text that the current view does not show. The listing search draws every line and compares what a person would see. It is slower, but it also finds text that Ghidra generates for display.

The selection is the link between commands. It is a set of address ranges, and the ranges need not touch. Any result table can become a selection, and many commands limit themselves to the selection. Ghidra can also build a selection from the program's own structure: all code reachable from the cursor, all data, or every address that refers to the current one. A **highlight** is a second set of the same kind that survives a mouse click.

A Ghidra reference starts at an address and at one part of the item there, either the mnemonic or a numbered operand. It ends in memory, in a stack slot, in a register, or in another program. Each reference has a type, such as read, write, call, or computed jump. An operand can have several memory references, and the one marked as primary decides how the listing prints the operand. A new reference also gives its target a default name, such as `LAB_` or `DAT_` followed by the address.

**Go To** accepts addresses, names with wildcards and namespace paths, expressions, and file offsets. Snapshot views keep their own history. The connected views share one.

## How IDA does it

IDA treats a search as a movement of the cursor. A search starts at the current address, runs in the current direction, and stops at the first match. A separate command repeats it. The option to find all occurrences produces a list instead.

There are three main searches, and the documentation is open about their cost. The byte search reads memory and is the fast one. The search for an immediate value decodes each instruction to compare its operands. The text search produces the text of every line, which makes it the slowest. Other commands move to the next code, data, unexplored byte, or doubtful operand.

A byte pattern is a list of numbers, quoted strings, and question marks. One question mark stands for one whole byte.

**Jump Anywhere** is the default way to move since version 9.4. One box accepts names, types, segments, expressions, and script variables. An index of the database runs behind it, so results appear during typing and are ranked by similarity. A plain number is offered as an address, as an offset from the image base, and as a file offset. The index is built in the background, so a new name can take a moment to appear.

IDA calls references cross-references, or xrefs. The kernel maintains them during analysis. One letter gives the type, such as `r` for a read, `w` for a write, and `p` for a call. Even the step from one instruction to the next is a type of its own, ordinary flow. References can also come from structures, structure members, and stack variables. A person can add or delete one in the cross references window. When an operand is converted to an offset, IDA creates the reference as part of that conversion.

IDA can search for the definition or the next use of a register and work out its value. It also highlights the word under the cursor, treats `AL`, `AX`, and `EAX` as one register, and keeps up to eight highlights in different colors. A name such as `A::B::C` counts as one word, and Alt-click picks one part of it.

The largest difference between the tools is the unit of work. Ghidra works on sets of addresses and passes them from one command to the next. IDA works on a cursor and on one anchored range, and puts its effort into moving fast. The set model suits a command line and scripts better, because the output of one search can be the input of another. The single box suits a person at a keyboard better.

## What this means for Autopsy

The core has to hold these facts:

- Every reference, with its source address, operand, target, kind, and origin. The origin separates what a person added from what analysis found.
- An index from target to source. "Who uses this?" is the most frequent question, and it must not require a scan.
- Bookmarks, with an address, a kind, a group, and a description.
- An address set type with union, intersection, and difference. Results, selections, and marked sets can all use it.

The navigation history and the current selection belong to a session, not to the program. The command line and the MCP server need them as explicit input and output instead.

This area depends on **loading** for memory and file offsets, on **processors** for operand values and for the bits that encode each operand, and on **disassembly** for items and their text. Most references come from **analysis**. Names come from **symbols**.

The hard parts are these:

- **Operand masks.** An instruction pattern needs to know which bits hold a register, an address, or a constant. The decoder has to report that for every processor.
- **References that must stay correct.** Each edit to code or data can create or remove references. An edit must not remove the ones a person added.
- **Text search at scale.** Rendering every line of a large program is slow. An index is fast but has to follow each change.
- **Ambiguous input.** `1000` can be a hex address, a decimal number, or an offset in one of several address spaces. The core should return all readings and let the caller choose.
- **Register searches.** A definition may lie on several paths, so one answer is not always enough.

A sensible order to build in:

1. Address sets, address expressions, and name lookup.
2. Byte search with masks, then the other input formats.
3. The reference store with its reverse index, then manual edits.
4. Searches for constants, text, and instruction patterns.
5. Combined results, flow selections, and search and replace.
6. Register searches, ranked lookup, and the features that need a graphical interface.

## Terms

- **Address expression.** A calculation that gives an address, such as `main + 0x10`.
- **Cross-reference.** A recorded link from one address to another. Also called a reference or an xref.
- **Immediate value.** A constant that is part of an instruction.
- **Image base.** The address where the first byte of a loaded program sits.
- **Mask.** A second row of bits that says which bits of a pattern must match.
- **Mnemonic.** The name of an instruction, such as `mov`.
- **Offcut reference.** A reference that lands inside an instruction or data item instead of at its start.
- **Operand.** A value that an instruction works on, such as a register, a constant, or an address.
- **RVA.** Relative virtual address, the distance of an address from the image base.
- **Thunk.** A small function that only passes control to another function.
- **Wildcard.** A symbol in a query that matches any value.
