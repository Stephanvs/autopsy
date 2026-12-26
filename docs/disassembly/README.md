# Disassembly

A program file is a row of bytes. Some bytes are instructions, some are numbers, text, or addresses, and some are only padding. This area decides which is which, shows the result as readable lines, and lets a person correct and annotate it. It answers the first question of anybody who studies a binary: what is at this address, and what does it mean?

## Format a listing

On the Linux x86-64 control flow sample, locate the division in `gcd` and compare the same bytes in two coordinate systems.

```sh
gut disassemble gcd+0x15 --count 2 --address function --address-width 4 --byte-group 2
gut disassemble gcd+0x15 --count 2 --address file --reverse-bytes --byte-separator : --uppercase
```

The first instruction starts at `gcd+0x0015`, or `file:0xF55`. The two commands show its bytes as `f775 f8` and `F8:75:F7`. The address links in JSON still refer to the program address `0x1001f55`.

Choose `--address absolute` (the default), `qualified` for the memory block and address, or `function`, `file`, `rva` or `block` for an offset. An ambiguous function or missing mapping falls back to the absolute address. RVA requires a recorded image base. Use `--address-width 1` through `16` to set the minimum digit count. `--uppercase` changes the case of hexadecimal address and byte digits.

`--bytes` displays up to 16 bytes per item. Any byte option also enables this column. Set `--byte-limit` and `--byte-group` between 1 and 64. Groups use a space unless you supply `--byte-separator` with up to four printable ASCII characters. `--reverse-bytes` reverses each instruction before applying the limit. Data stays in memory order. The next line always advances by the full item size.

## Annotate a program

Open the Linux x86-64 `control_flow-O0` sample. Add a header for the function and two lines above its division instruction.

```sh
gut comment gcd "Euclidean algorithm" --position header
gut comment gcd+0x15 "Compute the remainder" --position before
gut comment gcd+0x15 "The divisor is nonzero here" --position before --append
gut comment gcd+0x15 "a % b"
gut list comments --matching remainder
gut disassemble gcd
gut decompile gcd --comments header,before
gut remove comment gcd+0x15 --position before
gut undo
gut comment-history gcd+0x15 --position before
```

Each address has separate `before`, `beside`, `after` and `header` positions. Writing replaces the text at one position. Use `--append` to add a line instead. Editing and removing default to `beside`. A header belongs at a function entry or import. The table calls this position `function`. Use `--limit` and the returned `--after` cursor to page through comments, including several at the same address.

The listing repeats a short version of a function header at its direct callers. A stub's own header takes precedence over the import's. When a note addresses a byte inside an instruction or data item, the listing shows its offset below the item. These previews are limited to 256 UTF-8 bytes and four interior notes per item. Use `gut list comments` for the full text.

`gut comment-history PLACE` reports the author, Unix timestamp in seconds, request ID, action and previous and resulting text. Add `--position` for one position. The personal and suggestion journals each have their own history, including undo and redo. Rows preserve the order within each journal and use timestamps to interleave the two. Use `--json` to read multiline values with their original line breaks.

## What it covers

The full list is in [features.tsv](features.tsv). The features fall into these groups.

- **Code.** Turn bytes into instructions, either along the control flow or straight through a range. Override what an instruction does when the default reading is wrong. Turn a wrong result back into raw bytes.
- **Data and arrays.** Define numbers, pointers, arrays, and padding, and choose how each item is displayed.
- **Strings.** Define text with many kinds of terminators, length prefixes, and character sets. List the strings of a program, look for strings that nobody has defined yet, and attach translations.
- **Operands.** Show the same number as hexadecimal, as a character, as a named constant, as an address, or as a stack variable.
- **Comments.** Attach text beside, above, or below an item, repeat it at every reference, and link it to other places. The listing can also write comments of its own, such as the text of a string that an instruction uses.
- **Functions.** Record where a function starts, which addresses belong to it, and how it uses its frame. Tag functions and sort them into folders. The prototype, with attributes such as "never returns", belongs to [types](../types/README.md).
- **The listing.** Choose the columns, separators, banners, references, and colors, and fold away the parts that are not interesting now.
- **Patching.** Change bytes, compare them with the originals, undo single changes, and write the result to a file.
- **Organization.** Sort code and data into named groups that reflect how a person understands the program.

## How Ghidra does it

Ghidra divides memory into code units. A code unit is an instruction, a defined data item, or an undefined byte, which the listing shows as `??`. Data appears when a person or an analyzer applies a data type to bytes. The type decides the size and the meaning, and settings on the item or on the type decide the display.

Normal disassembly follows the control flow. Static disassembly decodes in sequence, and restricted disassembly follows the flow but stays inside the selection. A person can override the flow type of an instruction, and can shorten an instruction so that an overlapping one becomes visible.

A constant in an instruction gets a name through an equate, which is a text that replaces a number in the display. Ghidra uses the same mechanism for number formats. When a person converts an instruction operand to decimal, Ghidra stores an equate with a suitable name. Data items use a format setting instead.

A function has an entry point and a body. The body is a set of addresses, so it can have gaps, but two function bodies cannot overlap. A thunk is a function that stands for another function and shares its signature.

There are five kinds of comments: end-of-line, pre, post, plate, and repeatable. A comment can hold annotations, which are small pieces of markup that render as links to symbols, addresses, variables, web pages, or other programs. Ghidra keeps the history of each comment.

The listing is built from fields, and a formatter sets their order and width. The program tree adds a second structure on top of memory. It holds folders and fragments. Every code unit belongs to exactly one fragment of a tree, a program can have several trees, and the tree can limit what the listing shows.

## How IDA does it

IDA also separates instructions, data, and unexplored bytes. The commands for code, data, strings, and undefined bytes convert between them. Background analysis runs whenever the person is not giving commands, so a conversion at one address continues along the control flow.

Each operand has a representation, such as hexadecimal, character, enum member, stack variable, or offset. An offset can be computed from a segment, from a chosen base, from the image base, or from its own address. IDA marks a plain number as suspicious when it lies between two limits, because it may be an address. When no representation fits, a person can type the operand text by hand.

A function consists of a main part and optional tails, which are ranges elsewhere in memory. One tail can belong to several functions, and one of them is its owner. This differs from Ghidra, where shared code belongs to a single function.

Comments are regular or repeatable, and free text lines can come before or after an item. IDA can also print a built-in explanation for each instruction. General notes go into a notepad that is saved in the database.

Functions, segments, structures, and freely chosen ranges can be hidden behind one line. A hidden range has its own text and color. IDA organizes with folders inside its lists, such as the function list, instead of a tree over the address space.

Patched bytes stay in the database beside the original values. A window lists them, single patches can be reverted, and the changes can be written to the input file. Ghidra stores the original file bytes too, and its Original File exporter writes a file with or without the changes, but its documentation describes no list of patches.

## What this means for Gutted

The core has to hold these facts:

- the kind and the extent of every item, with a fast lookup from any address to the item that contains it
- the current bytes and the original bytes
- the display choice for each operand and each data item, separate from the value
- comments by address and kind
- functions as sets of ranges, with attributes
- hidden ranges, colors, and the named groups of a program

The listing itself is a result and not a stored fact. The core should produce its lines as structured pieces, so that the command line tool, the MCP server, and the graphical interface print the same text and can still tell an address from a comment.

This area needs a memory map from [loading](../loading/README.md) and an instruction decoder from [processors](../processors/README.md). It supplies items to [analysis](../analysis/README.md), which makes the same edits automatically. [Types](../types/README.md), [symbols](../symbols/README.md), and [search](../search/README.md) add data types, names, and references to the listing.

Some parts are hard:

- **Overlapping code.** Two instructions can share bytes, and both can be valid. A model with one item per byte cannot show both.
- **Undoing a mistake.** One wrong start can create thousands of false instructions. Removing them must not remove code that something else still refers to.
- **Shared code.** Ghidra and IDA disagree about blocks that several functions use. Gutted has to choose a model early, because graphs, stack tracking, and the decompiler depend on it.
- **Strings.** Terminator, length prefix, unit size, and character set are independent choices. They belong in a description of the string and not in a fixed list of string types.
- **Speed.** A listing can have millions of lines. The core has to produce any part of it without computing the lines before that part.

## Strings and typed data in Gutted

Open the control flow sample and find the instruction that uses a format string.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut list strings --matching "%s%s"
gut references 0x1000988
gut disassemble 0x1002165 --count 1
gut disassemble 0x1000988 --count 1 --bytes
```

The string list shows one matching row.

```text
0x1000988  char [5]  "%s%s"  0x1002165  referenced
```

The five bytes (`2573257300`) include the trailing zero. The instruction at `0x1002165` in `copy_twice` loads the address of the string. Its listing ends with `; "%s%s"`. If an instruction points into a string at a code unit boundary, the preview starts there. The listing can follow one pointer and show up to four distinct strings or import names beside an instruction.

`gut list strings` lists defined character arrays in address order. It shows up to four references to the start of each string and counts any others. The last column reads `referenced` when at least one such reference exists and `text` otherwise. A preview uses up to 256 bytes and ends in `...` when clipped. The type gives the full length in code units.

`--matching` looks for a case-sensitive substring in any displayed column. Each page holds up to 1,000 rows by default. Use `gut list strings --after 0x1000988 --limit 10` to see the next ten strings after that address. The [coverage list](../analysis/README.md#function-discovery-and-coverage) uses a row number for `--after`.

The [string scan](../../core/analysis/strings.blood) runs during analysis. It looks for zero-terminated UTF-8 and aligned UTF-16 and UTF-32 in readable program data backed by the file. Wide strings use the program's byte order. Without a pointer to the start, a candidate needs at least four characters and must pass additional checks on its contents. A pointer can help identify shorter text. The scan can miss wide strings with few ASCII characters. If a candidate runs for 16,384 bytes without a terminator, check `gut list problems`.

The [data analysis](../../core/analysis/data.blood) uses the width of a load or store to infer integers up to eight bytes wide and four- or eight-byte floating-point values. A matching index stride identifies the first array element. The instruction alone gives no upper bound for the array.

When you [import a C header](../types/README.md#import-a-c-header), the listing keeps typedef names and uses the underlying type to read scalar values and array elements. For an enum it shows the first matching constant among the first 4,096 members. If there is no match it prints the value. Cyclic aliases or declarations whose sizes disagree with the data can leave the bytes undecoded.

## Terms

- **Code unit or item.** One instruction or one data value, with all the bytes it occupies.
- **Undefined or unexplored byte.** A byte that nobody has classified yet.
- **Control flow.** The order in which a processor can reach instructions through jumps, calls, and returns.
- **Operand.** An input of an instruction, such as a register, a number, or an address.
- **Offset.** A number that stands for an address, often measured from a base.
- **Offcut.** An address inside an item, after its first byte.
- **Equate.** A name that the listing shows in place of a number.
- **Function chunk or tail.** A part of a function that is separate from its main part.
- **Thunk.** A small function that only passes control to another function.
- **Repeatable comment.** A comment that also appears at every reference to its address.
- **Plate comment.** A comment in a frame above an item.
- **Fragment.** A named set of addresses in a Ghidra program tree.
