# Collaboration

This area covers how analysis results are stored, protected and shared. A person who studies a binary spends days on names, types and comments, and all of that work lives in a database. The area answers the question: how do I keep this work safe, go back when I make a mistake, and combine it with the work of other people?

The full list of features is in [features.tsv](features.tsv). The evidence for each one is in [sources.tsv](sources.tsv).

## What it covers

- **Databases.** Saving, packing, upgrading and repairing the file that holds one analyzed program. A setting can keep the details of its author out of the file.
- **Snapshots and undo.** Snapshots are named restore points that last. Undo reverses recent steps and is limited in size.
- **Projects.** A container for many programs, with folders, links, archives and a list of recent work.
- **Version control.** Checking files out and in, reading their history, and finding out who works on what.
- **Git.** Storing databases in an ordinary Git repository, with helpers for storage and merging.
- **Merging.** Combining two edited copies of a database, either automatically or with a person who settles conflicts.
- **Servers and access.** Hosting shared repositories, managing accounts, and controlling who can read or change what.

Comparing two databases without merging them belongs to the comparison area. Links that open a program from outside the tool, and unattended runs on a shared repository, belong to scripting.

## How Ghidra does it

Ghidra organizes work in **projects**. A project holds programs, data type archives and other files in a folder tree. Files are private until somebody adds them to version control. A project that is not shared keeps its versions in the project folder, so history works without a server.

A **shared project** points at a repository on a Ghidra Server. The model is checkout and check-in. A checkout creates a local copy and records the version it came from. A check-in creates the next version on the server. If somebody else checked in first, the changes must be merged at that moment.

Some edits cannot be merged. Adding or moving memory blocks and changing the processor language need an **exclusive checkout**, which blocks all other checkouts of the file.

The **Merge Tool** works through a fixed order of phases: memory, program trees, data types, register values, the listing, external program names, and property lists. The listing phase covers code units, functions, symbols, references, bookmarks and comments. Each phase first applies changes that do not conflict and then asks about the rest. The person sees four versions: Latest, Checked Out, Original and Result. Merging needs the graphical tool. In a batch run, a check-in that needs a merge fails.

Undo works on transactions. Each edit is a named step, and a list shows the steps that can be undone or redone. A separate plugin writes recovery files on a timer, so unsaved work can survive a crash.

The server supports local passwords, personal certificates, Active Directory, LDAP and other login modules. Access rights apply to a whole repository: read-only, read and write, or administrator.

## How IDA does it

IDA has no project container of its own. One window holds one **database**, normally a single packed file. While it is open, the database can also exist as unpacked files, which are faster to open but easier to damage.

IDA offers **database snapshots**, which are restore points that a manager window can restore, rename and delete. Ghidra has no direct counterpart. Its closest match is a version in a private project. Undo in IDA returns the whole database to its state before an action, including changes that analysis made in the meantime. The history is kept in memory and is lost when IDA exits.

Sharing is an add-on called **Teams**, with two back ends:

- **Git** is the default since version 9.4. Each person works in a clone and uses commit, pull and push. A helper called `git-ida` converts databases to a compact form for storage. With Git LFS, it splits large databases into chunks and stores only the changed ones.
- **Vault** is an older dedicated server that the vendor plans to retire. It adds pending change lists (worklists), one commit for many files, and access rules for single folders. The `hv` command gives access to it from a terminal.

Both back ends use the same merge mode. It runs as a series of steps, one for each kind of fact, and a person can move forward through the steps but not back. An automatic merge can run in a background process with no window. It can stop at the first conflict, or let one side win every conflict.

The main differences are these:

| Question | Ghidra | IDA |
|---|---|---|
| What is shared? | Files in a project repository | Files in a folder or Git clone |
| When do people merge? | At check-in or update | At pull, or before a commit |
| Can a merge run without a window? | No | Yes |
| Can a file be locked? | Yes, with an exclusive checkout | The documentation describes no lock |
| Can segment changes be merged? | No, they need a lock | Yes, as a merge step |
| Can both sides of a conflict be kept? | Yes, for several kinds of item | The documentation describes no such choice |

## What this means for Autopsy

The core has to hold more than the current state of a program. It needs these facts:

- A stable identity for each item, such as a type, a function or a comment, so that two copies can be matched.
- The version that a working copy started from. Without this base, a merge cannot tell an addition from a deletion.
- A record of which items changed, so that saving, merging and change marks do not have to compare everything.
- Transactions that either complete or leave no trace. Undo, crash recovery and safe cancellation all depend on them.

Every area that stores facts in the database depends on this one, because each kind of fact needs its own rule for conflicts. The comparison area should share the same engine. IDA treats a diff as a merge of two databases in which neither one changes, and that is a good model to follow.

The hard parts are these:

- **Dependencies between facts.** A changed structure affects function signatures, stack variables and references. Both tools solve this with a fixed order of steps.
- **Matching items.** Names change, so a name alone is not a safe key. IDA matches local types by name first, and then by number and base type.
- **Undo during analysis.** IDA documents that automatic analysis fills the undo buffers within minutes. The size limit and the option to pause recording have to be part of the design from the start.
- **Old files.** Both tools upgrade older databases, and an older release cannot open the result.

A sensible order to build in:

1. Build the database with transactions, undo and redo.
2. Add saving, packing, crash recovery and format upgrades.
3. Add projects, folders and local versions.
4. Add the three-way merge as a library function, and run it from the command line with a policy for conflicts.
5. Add Git storage and the Git merge driver.
6. Add the merge window on top of the same merge function.
7. Add a dedicated server only if Git does not cover a real need, such as file locks or access rules for folders.

The command line comes first in Autopsy, so a merge without a window matters more here than it did for Ghidra.

## Terms

- **Base:** the common version from which two edited copies started.
- **Check out, check in:** take a working copy of a file, and store it as the next version.
- **Commit, push, pull:** in Git, record a version locally, send it to a server, and fetch the versions of others.
- **Conflict:** two people changed the same fact in different ways.
- **Hijacked file:** in Ghidra, a private file with the same name as a file in the repository.
- **Merge driver:** a program that Git calls to merge files of a certain type.
- **Packed database:** a database stored as one file, usually compressed.
- **Repository:** the place that keeps all versions of a set of files.
- **Site:** in Vault, the link between the server's files and one local folder.
- **Three-way merge:** a merge that compares both copies with their base.
- **Transaction:** a group of changes that takes effect as a whole or not at all.
- **Worklist:** in Vault, a named list of changes that are not committed yet.
