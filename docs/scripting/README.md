# Scripting and extensions

A reverse engineering tool never does everything a particular binary needs. The scripting area covers how a person makes the tool do more: small scripts, installable extensions, unattended runs from the command line, and programs that load the engine as a library. It answers the question "how do I repeat this work on the next thousand files, or teach the tool something its authors did not know?"

The full list is in [features.tsv](features.tsv).

## What it covers

- **Languages and runtimes.** Which languages a script can use, how the tool finds the interpreter, and how scripts import other code.
- **Programming interfaces.** Reading and changing the program, starting analysis, decompiling, driving the debugger, and storing results from code.
- **Interaction.** Prompts, progress, tables, windows, menu commands, and events that call back into a script.
- **Extension points.** The places where new code plugs in, such as a file loader, an analysis pass, a debugger back end, or a view. New instruction sets and assembler extensions are in the [processors](../processors/README.md) area.
- **Plugins and packages.** How an extension starts and stops, how it is packed, installed, checked, and shared.
- **Script management.** Listing, editing, and running scripts inside the tool, and working on them in Eclipse, Visual Studio Code, or another editor.
- **Headless runs.** Importing, analyzing, and saving programs with no interface, including the switches that control each step.
- **Links and configuration.** Web-style links to an address in a program, plus settings files, environment variables, user folders, and limits on processor cores and memory.

## How Ghidra does it

Ghidra is a Java application, and its scripts are Java classes that extend `GhidraScript`. The tool compiles a script when it changed and loads it without a restart. Each script folder becomes an OSGi bundle, which is a module that declares the packages it imports and exports. Comments at the top of the file carry metadata such as `@category`, `@menupath`, and `@keybinding`, and the Script Manager reads them to build its list and menus.

Python 3 comes from PyGhidra, which connects a normal Python interpreter to the Java classes. Python 2 still exists as an optional Jython extension. A Python script that does not name a runtime with `@runtime` gets PyGhidra. Python packages can register code that PyGhidra calls each time it starts.

Larger features are plugins. A tool window in Ghidra is a set of plugins, and the user picks the set in a configuration dialog. Plugins find each other through services, and tools exchange events such as a cursor move. Other extension points, such as loaders and analyzers, are found by class name at startup and need no switch. An extension is a folder or zip file with an `extension.properties` file. It records the Ghidra version it was built for.

`analyzeHeadless` runs the engine without an interface. It always works on a project, which is a folder of saved programs, or on a shared repository named by a `ghidra://` URL. One command can import many files and descend into folders and archives. Scripts run before and after analysis of each program, and a script can tell the run to stop, keep the program, or delete it. A `.properties` file can supply the answers to a script's prompts.

## How IDA does it

IDA is a native application with three programming layers. IDC is a small C-like language that is built in. IDAPython exposes the C++ interface to Python 3. The Domain API sits on top of IDAPython with fewer and simpler calls. The C++ SDK is the lowest layer, and plugins, loaders, processor modules, and debugger modules use it.

Extension is driven by events. A plugin registers hooks and receives calls for database changes, interface actions, processor decisions, debugger events, and decompiler stages. Some hooks can replace the default result. A script can change how one instruction decodes, supply the contents of an address that is not loaded, or rewrite the decompiler's intermediate code and syntax tree.

Plugins live in a `plugins` folder and describe themselves in `ida-plugin.json`. The manifest lists supported versions, platforms, Python packages, and settings. A separate command-line program, HCLI, installs, checks, and upgrades plugins from a public index that is built from GitHub releases. IDA 9.5 extends the manifest idea to loaders, processor modules, type libraries, signatures, and themes, and an extension pack bundles several kinds.

There are two ways to run without the interface. The older one is the `idat` program with switches such as `-A`, `-B`, and `-S`. The newer one is idalib, which loads the engine into a Python or C++ process. Both work on one database at a time, so a batch over many files is a loop that the user writes.

The two tools differ most in three places:

- **Unit of work.** Ghidra's command line understands projects, folders, and wildcards. IDA's understands one file.
- **Depth of hooks.** IDA lets a plugin step into decoding and decompiling. Ghidra expects a new processor definition for the first and offers call replacements, not rewrite rules, for the second.
- **Distribution.** IDA has an index, dependency installation, and a package checker. Ghidra installs a zip file and compares versions.

## What this means for Autopsy

The core library is the scripting interface. If the command-line tool, the MCP server, and the graphical interface all call the same functions, a script can do whatever they can do. That is easier to hold to from the first release than to add later.

The core has to hold these facts:

- a stable identity for each function, type, comment, and reference, so a script can keep one across an edit
- a change log that groups edits into one undo step and reports them as events
- key and value storage per address and per program, owned by a named extension
- registries of loaders, processors, analyzers, exporters, and formats, filled the same way for built-in and external code
- a progress and cancel object that every long operation accepts

This area depends on nearly all others, because each one contributes calls and extension points. It depends most on collaboration for projects and undo, on loading for the import that every unattended run starts with, on analysis for the pipeline that custom passes join, and on interface for prompts and windows.

These parts are hard:

- **Prompts without a user.** A script asks for an address, and the answer comes from a dialog, an argument, or a file. The request has to be data that the front end answers. It cannot be a direct call to a window.
- **Compatibility.** Both vendors ship layers that keep old scripts running. A small stable interface beside the full one limits what can break.
- **Threads.** Both tools make scripts hand interface calls to one thread. IDAPython also checks the thread and reports an error for every function that is not marked as safe. Autopsy needs its rule for reads and writes from other threads before plugins exist.
- **Trust.** A script or extension runs with the rights of the user. Neither set of documents describes a sandbox.

A sensible order to build in:

1. The headless run: import, analyze, run a script, save, exit code, and log file.
2. The scripting interface over the core, with arguments, prompts as data, and one undo step per script.
3. The library form of the engine, because it is the same interface without the command line.
4. Registries for loaders, analyzers, and exporters, used by the built-in ones first.
5. Extension packages with a manifest, version checks, and install and remove commands.
6. Events and deeper hooks into decoding and decompiling.
7. The script list, editor, console, and links, once a graphical interface exists.

## Terms

- **Script.** A source file that the tool runs on request, without a separate build step.
- **Plugin.** Code that the tool loads and keeps, usually to add commands or react to events.
- **Extension.** An installable package that contains plugins, loaders, scripts, or data.
- **Extension point.** A place where the tool looks for outside code of a given kind.
- **Headless.** Running with no graphical interface and nobody to answer a dialog.
- **Hook.** A function that the tool calls when something happens, sometimes with the power to change the outcome.
- **Bundle.** In Ghidra, a script folder or jar file that declares which packages it uses and offers.
- **Manifest.** A small file that describes a package, such as its name, version, and requirements.
- **Virtual environment.** A private copy of a Python setup with its own packages.
- **Deep link.** A web-style address that opens a program at a given place.
- **Batch run.** One command that processes programs without further input.
