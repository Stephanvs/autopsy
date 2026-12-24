# Assistants

This area covers language models and trained models that help a person study a binary. The question it answers is how to hand part of the work to a machine without losing track of what is fact and what is guesswork. An assistant can read pseudocode, follow references, run code in an emulator and rename functions. A person still has to see where each claim came from, approve the changes, and undo the ones that turn out wrong.

The full list is in [features.tsv](features.tsv).

## What it covers

- **Access for agents.** Typed calls let an agent read and edit a program. The rows that start with "Agent" each name one kind of access, such as reading code or changing types. The capability behind the call belongs to another area, so the emulator, for example, is one row here and many rows in [emulation](../emulation/README.md).
- **A protocol server.** An outside coding agent connects over the Model Context Protocol and uses the same tools.
- **A built-in assistant.** A chat panel with its own agent loop, model settings, saved conversations and actions on selected code.
- **Control.** Permission groups, approval prompts, masking of confidential names, and undo steps for agent edits.
- **Lasting knowledge.** Notes that belong to a binary, and investigations that track a question, its claims and their evidence.
- **Work across programs.** Several open programs, several agents on one program, and engines that run without a window.
- **New analyses for agents.** A few tools compute something that no other view shows, such as a ranking of functions or a search for loops that walk an array.
- **Trained models.** A classifier that learns what function starts look like in one program and finds the ones that analysis missed.

## How Ghidra does it

Ghidra 12.2 ships no chat panel, no agent and no protocol server, and its documentation mentions none of them. Two related features do exist.

The first is a mark for origin. Every name and every function signature has a source, and AI is one of the possible values, next to default, analysis, imported and user defined. A signature that came from a model can therefore stay distinguishable from one that a person set.

The second is the MachineLearning extension. Its plugin trains random forest models on the program that is open. Known function starts are the positive examples, and addresses inside functions are the negative ones. The features are the bytes before and after an address. The plugin trains one model for each combination of settings and shows test statistics for all of them. A person picks a model, looks at its test errors, and applies it to code areas of the same program that no function covers, or to another program. The result is a table of addresses with probabilities, and from there a person can disassemble code and create functions. No outside training data is needed, which suits a program from an unknown compiler.

## How IDA does it

IDA has two products for this, and both are add-ons with their own release cycle.

**IDA MCP** is an open-source server for outside agents. Its documentation shows three main tools, which open a database, run Python against it, and close it. The agent writes code against the programming interface instead of choosing from a long tool list. The server attaches to a database that is open in the IDA window or starts an engine without a window. Several agents on one machine can share a database and see the changes of the others.

**Assist** is an assistant inside the IDA window. It has more than 130 typed tools, and many of them accept a batch of targets and return a status for each. A person can sign in with an account of a model provider, enter an API key, or use a local model server. The agent loop starts with fixed instructions on method. Look at the code before answering, prefer pseudocode over raw disassembly, make the smallest change, and check again after each edit.

Three ideas in Assist deserve attention:

- **Permissions belong to groups of tools.** Reading the database is always allowed. Edits, scripts, shell commands and file access can each be on, off, or ask first. The prompt shows the exact change.
- **Evidence is part of the data model.** Triage refuses certain claims unless they name something concrete in the database. An investigation settles a claim only with cited evidence, and that evidence can be checked against the live database later.
- **Knowledge belongs to the binary.** Findings live in a local SQLite store under the MD5 hash of the input file. Notes from outside agents or other databases wait in a queue until a person accepts them.

Assist also links all open IDA instances of one user, so a question can span an executable and its libraries. It bundles its own bridge for outside agents, with the same tools and permission checks. An emulator lets the agent test a theory by running the code.

The two IDA products take opposite positions on tool design. IDA MCP gives an agent few tools and a programming language, and Assist gives it many narrow tools with checked arguments. Few tools cost less context and allow anything the interface allows. Narrow tools are easier to restrict, to undo and to audit. A script that runs inside IDA can bypass the edit permission, and the Assist documentation says so.

## What this means for Autopsy

The core has to hold these facts:

- The origin of every name, type and comment, with a separate value for AI.
- Undo steps that group the edits of one agent request.
- Notes with anchors in the code, an author, a review state and a history.
- A revision number for the program, so that a cached answer can be recognized as old.
- A stable way to name a location that survives a rebase, such as a file offset.

This area depends on all the others, because each agent tool is a thin layer over one of them. An agent cannot read pseudocode before the decompiler exists. The emulation tools need the emulation area, and the file and script tools need scripting. Sharing an open program with several agents needs the locking and change events that collaboration also uses.

Some parts are hard. Text from a binary is hostile input, because a string can contain instructions aimed at the model. Large results have to be cut without hiding the part that matters. A connection can drop in the middle of an edit, and repeating the call may apply the edit twice. A program can change between the moment an agent reads it and the moment it writes.

A sensible order to build in:

1. Read-only tools over MCP for functions, disassembly, strings, references, imports and bytes. Give every tool a schema and batch input from the start.
2. Open and close programs, with a handle for each and an explicit target for every call.
3. Edit tools with undo steps, the AI origin, and one permission group for edits.
4. A script tool and SQL queries, which cover the cases that no narrow tool handles.
5. Notes for each binary, with review of outside proposals.
6. Access to pseudocode, types and the emulator as those areas arrive.
7. Analyses made for agents, such as function ranking and guarded edits.
8. The chat panel, model connections and investigations, which only make sense once a graphical interface exists.

The server should come well before the panel. Outside agents already have an agent loop, model settings and saved conversations, so good tools give most of the value for a fraction of the work.

## Terms

- **Agent.** A program that lets a language model call tools in a loop until a task is done.
- **Agent loop.** The part of an agent that sends a request to the model, runs the tools it asks for, and returns the results.
- **Anchor.** The place in a program that a note or a claim refers to, such as a function or an address range.
- **Compaction.** Replacement of old conversation turns with a summary, to free space for new ones.
- **Context.** Everything that a model can see during one request, measured in tokens.
- **False positive.** An address that a trained model reports as a function start although it is not one.
- **MCP.** Model Context Protocol, an open protocol through which agents find and call tools on a server.
- **Random forest.** A model that lets many small decision trees vote on an answer.
- **Token.** A short piece of text, the unit in which models read, write and charge.
- **Triage.** A first pass over an unknown binary that decides what it is and what to read first.
