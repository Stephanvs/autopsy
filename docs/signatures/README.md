# Signatures

A program contains code that its authors did not write. A linker copies in a C runtime, a compression library, or a whole user interface framework, and a stripped file no longer says which functions are which. This area recognizes that code. It answers the question "has somebody already identified this function?", and it gives the function its known name so that you can spend your time on the rest.

The full list of capabilities is in [features.tsv](features.tsv).

## What it covers

- **Exact recognition of library functions.** A signature describes a function without the bytes that a linker changes. The engine compares each function in the program with the signatures and names the ones that match. Most of the work is in deciding between look-alike functions.
- **Startup code and compiler detection.** The code at the entry point often shows which compiler built the program. That decides which signatures are worth trying and where the real `main` function is.
- **Signature sets.** You choose, test, apply and update sets of signatures. Each set covers a library, a version and a set of build options.
- **Building signatures.** You make your own sets from static libraries, object files, or a program that you have already analyzed.
- **Similarity search.** This finds functions that behave alike when the bytes differ, for example after a compiler upgrade or on another processor.
- **Shared function stores.** A store keeps what people learned about each function, on one machine or on a server for a team.
- **Function start patterns.** These byte patterns do not identify a function. They say what the first bytes of a function usually look like. The analysis area runs the search, and this area keeps the pattern files, tests them and mines new ones.

## How Ghidra does it

Ghidra has three separate mechanisms.

**Function ID** is an analyzer that works on instructions. It computes two 64-bit hashes for each function. The full hash covers the mnemonics, the registers and part of the addressing modes, but not the values of constants. The specific hash adds the constants that do not look like addresses. The analyzer looks up the full hash in the active databases and scores each candidate. An instruction counts 1.0, a matching constant adds 0.67, and callers and callees that also have a match add their own instructions. A candidate below the instruction count threshold is dropped.

A database holds libraries, and each library has a name, a version and a variant. You fill a database from programs that are already in a Ghidra project, so the importer and the disassembler do the parsing. When one record keeps giving wrong names, you can block it or demand more evidence for it. Ghidra ships databases for the static libraries of Visual Studio on x86.

**BSim** works on behavior. The decompiler normalizes a function, and BSim hashes small pieces of its data flow and control flow into features. Two functions are compared as weighted feature vectors. Similarity is the cosine of the two vectors. Confidence is a log likelihood ratio that also takes the size of the match into account. Records live in a local H2 file, a PostgreSQL server or an Elasticsearch cluster. The `bsim` command creates, fills and maintains the store, and `bsim_ctl` runs the PostgreSQL server.

**Function start patterns** are XML files for each processor and compiler. A pattern can demand conditions, such as a defined item before the match or a number of valid instructions after it. It can also name the function or mark it as a thunk. The Function Bit Patterns Explorer collects the bytes around known functions and mines them for new patterns.

## How IDA does it

**FLIRT** works on bytes. A signature holds the first 32 bytes of a function, with wildcards for every byte that the linker may change. All patterns of a set form a tree, so functions with the same opening bytes share a path. A CRC16 over the following bytes, a single differing byte, or the name of a called function separates patterns that are still equal. Special startup signatures run at the entry point. They set the compiler, find `main`, and choose the signature sets and the type library.

Version 11 of the format, new in IDA 9.5, also stores every reference that a library function makes. After a match, IDA follows those references and names the helpers and the data they lead to, even when a helper is too short to match alone.

Command-line parsers turn ELF, COFF, Mach-O, OMF and other objects into a text pattern file. The `sigmake` tool compiles that file into a signature and reports collisions for a person to resolve. The Makesig plugin does the same for an open database. IDA Feeds tests a folder of signatures against a program and applies the ones that match.

**Lumina** is a server that maps an MD5 hash of each function to metadata. The metadata includes the name, prototype, comments, stack frame and operand formats. There is a public server, and an organization can run a private one. When two people send metadata for the same function, the server scores both and keeps the better one. The program file itself is never sent.

**Patfind** searches for function starts. Its pattern files are based on Ghidra's format.

The two products differ in four ways that matter for a design:

- Function ID needs disassembled functions. FLIRT needs only bytes, so it can also find functions that analysis missed.
- Function ID keeps doubtful records and rejects them by score during matching. FLIRT settles collisions when somebody builds the signature.
- BSim finds similar functions. FLIRT and Lumina find only equal ones, apart from the masked bytes.
- A BSim search returns names, prototypes and the program behind a match. Lumina returns the analyst's work on the function itself, including comments and stack variables.

## What this means for Autopsy

The core has to hold the body of each function, its callers and callees, and for each operand whether it is an address or a constant. It also needs a record of every match with the library, the score and the losing candidates. Each name needs an origin, because a library match must not silently replace a name that a person typed.

This area depends on several others. Loading reads object files, archives and relocations. Processors say which bits of an instruction hold an address. Analysis and disassembly supply function boundaries. Symbols demangle names, types supply prototypes, and the decompiler supplies the features for similarity search.

These parts are hard:

- **Wrong names.** A wrong library name misleads a reader more than a missing one. Small functions cause most of the errors, so the size limit and the call evidence belong in the first version, along with a script that measures wrong and missed names.
- **Identical functions.** C++ destructors and wrappers often compile to the same bytes. The engine has to report several candidates instead of guessing.
- **Signature content.** Libraries have licenses. A signature set should hold hashes, masks and names, and no library code.
- **Stability.** A feature vector changes when the decompiler changes. BSim gives the decompiler its own version number for this reason, and a store has to record that number.
- **Hostile input.** Signature files and object files come from strangers. IDA's release notes list crashes from crafted files of both kinds.

Recognition needs function boundaries, so it starts after the analysis area can find functions. Masked hashes come first, with a local signature database, a builder for ELF and COFF objects, and scoring by callers and callees. The command line can use all of that. After that come set selection, trial matching, startup detection, and names that follow references. Similarity search has to wait for the decompiler. A local function store comes before any server, since the server adds only transport, accounts and history.

## Terms

- **Collision.** Two or more library functions that have the same signature.
- **Confidence.** A score for how unlikely it is that a match happened by chance.
- **False positive.** A function that received the wrong name.
- **Feature.** A small piece of a function's data flow or control flow, stored as a hash.
- **Library function.** A function that came from a reusable library and not from the program's own source.
- **Metadata.** What analysts know about a function, such as its name, its prototype and its comments.
- **Relocation.** An entry in an object file that marks bytes for the linker to fill in.
- **Signature.** A compact description of a function that is enough to recognize it elsewhere.
- **Startup code.** The routines that a compiler places before `main`.
- **Statically linked.** Built with library code copied into the program instead of loaded from a separate file.
- **Stripped.** Without the symbol table that names the functions.
- **Thunk.** A function that only jumps to another function.
- **Wildcard.** A position in a pattern that matches any value.
