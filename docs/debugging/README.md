# Debugging

Debugging means running a program under control. You stop it at a chosen point, look at its registers and memory, and let it continue. Static analysis tells you what a program could do. A debugger answers a narrower question: what does this program do on this run, and with which values? Packed code, computed jumps, and data that arrives over the network are often visible only this way.

The full list of features is in [features.tsv](features.tsv).

## What it covers

- **Sessions.** Launching a program, attaching to a running one, ending the session, and remembering the settings for next time.
- **Back ends.** A back end is the part that talks to the target. There is one row for each operating system interface, external debugger, emulator, kernel, and Java or Android runtime.
- **Remote work.** Small debug servers, connections over SSH, passwords, and encryption.
- **Execution control.** Stepping, running to an address, and running backwards through a recorded target.
- **Events and breakpoints.** Stopping at instructions, memory accesses, library loads, signals, and exceptions, with conditions and scripts that decide whether a stop matters.
- **Execution traces.** Logs of the instructions, blocks, or calls that ran, and tools that compare, filter, and replay them.
- **Recordings and time.** Saved states of a whole session, and ways to move between them.
- **Live views.** Memory, code, registers, threads, stacks, variables, and watches.
- **Address mapping.** Relating the analyzed program to the place where the system loaded it.
- **Calls into the target.** Running one function of the stopped program with arguments of your choice.

Four neighbours own nearby work. The emulation area runs code without a real target. The symbols area imports debug information, including PDB data for a loaded module, and maps source paths. The search area searches the memory of a running process. The scripting area describes the programming interface that drives a session or adds a back end.

## How Ghidra does it

Ghidra has no debugger engine of its own. It drives existing ones: gdb, lldb, Microsoft's dbgeng, x64dbg, drgn, and the Java Debug Interface. A launcher script opens the external debugger in a terminal window and loads an agent into it. The agent connects back to Ghidra through a protocol called Trace RMI.

The agent describes the target as a tree of objects, such as processes, threads, and modules, and a schema says what each object means. It also declares the methods it supports, and Ghidra turns those methods into menu actions. A back end can therefore offer something that Ghidra has never heard of.

Everything the agent reports goes into a trace database. Each stop adds a snapshot, and every object, memory value, and comment has a lifespan measured in snapshots. The windows read the database, not the target. Going back in time shows the same windows with older data, and a finished session can be saved, reopened, and shared through a server. Memory that was not read at the current snapshot is marked as stale.

Programs and traces are separate databases. A table of static mappings relates address ranges in one to ranges in the other. Ghidra usually fills the table from the module list, then keeps the static and dynamic listings on the same spot. Breakpoints live in the program as bookmarks, and one logical breakpoint can have locations in several targets.

A control mode decides what the buttons and edits act on: the live target, the recording, or an emulator that continues from a snapshot.

## How IDA does it

IDA ships its own engines for Windows, Linux, macOS, and Android, each as a debugger module behind one common interface. The same engines are built into small server programs for remote machines. Other modules speak to dbgeng, GDB stubs, Apple's debugserver, the Dalvik runtime, Bochs, and Intel PIN.

IDA works in one database. When a session starts, it moves the analyzed program to the address where the system loaded it. The rest of the process appears as temporary debugger segments, which disappear at the end unless you take a memory snapshot. You see one listing instead of two.

Tracing is off until you turn it on. IDA can record instructions, basic blocks, or functions, and it can add single entries through tracepoints. A saved trace can be laid over another one to color the differences. The trace replayer is itself a debugger module, so the normal step commands work on a recording.

Three more parts have no close match in Ghidra:

- Appcall runs a function of the target from a script, and uses the function's type to pass arguments and read the result. Ghidra can only evaluate an expression in lldb or invoke a Java method that takes no arguments.
- A breakpoint condition can run in the debug server, which saves a network round trip for every hit that fails the test.
- Source files can be shown and stepped through during a session.

The two designs differ most in what they remember. Ghidra records every stop and lets you go back to it. IDA shows the present, and looks at the past only through a trace, a replay, or a time travel file from WinDbg.

A `-` in the table means that the tool does not offer the feature itself. The external debugger's own command line may still reach it.

## What this means for Autopsy

The core has to hold these facts:

- The session: back end, processes, threads, stack frames, and whether each thread runs.
- Registers for each thread and frame, and memory with a mark for bytes that were not read at this stop.
- Memory regions, loaded modules, and the mapping from analyzed programs to live addresses.
- Breakpoints as a person asked for them, separate from the addresses where they were placed.
- An ordered list of events, each with the state that was seen at that moment.

This area depends on loading for modules and memory maps, processors for registers and decoding, and analysis for stack frames. It needs types to show values and call functions, symbols for debug information, and emulation to compute states between two stops.

The hard parts are these:

- **Threads.** Stepping over a breakpoint means removing it for a moment while other threads may run through the same address.
- **Permissions.** macOS lets only signed debuggers or root control another process, and protects system programs further.
- **Uneven stubs.** GDB stubs differ in packet size, stepping support, and how they report a breakpoint hit.
- **Volume.** An instruction trace of a short run can hold millions of events, so storage and lookup by address and time need a design of their own.
- **Calls into the target.** A failed call must leave the target exactly as it was.

A sensible order to build in:

1. The session model and the recording. Every later view reads from them, and adding history to a model that only knows the present means rewriting it.
2. A client for the GDB remote protocol. One protocol reaches gdbserver, QEMU, virtual machines, and hardware probes, and it can be tested without special permissions.
3. Stepping, registers, memory, and software breakpoints, all usable from the command line.
4. Address mapping, so that names from static analysis appear in the live target.
5. Native back ends for Linux, then Windows, then macOS.
6. Conditions, scripts, stack unwinding, local variables, and calls into the target.
7. Execution traces, their comparison, and running backwards.
8. Kernels, phones, Java, and the drawn timelines, which need the graphical interface.

## Terms

- **Target.** The program, kernel, or machine that is being debugged.
- **Back end.** The component that controls the target, either built in or an external debugger.
- **Stub.** A small piece of code on the target side that answers debugger requests, such as gdbserver.
- **Software breakpoint.** A trap instruction written over the original code.
- **Hardware breakpoint.** An address held in a processor register that stops execution or a memory access. Processors have only a few.
- **Watchpoint.** Another name for a breakpoint on memory access.
- **Page breakpoint.** A breakpoint made by removing the permissions of a memory page.
- **Tracepoint.** A breakpoint that writes a log entry and lets the target continue.
- **Execution trace.** A log of what ran, instruction by instruction or in larger units.
- **Recording.** The stored states of a session. Ghidra calls it a trace, and one state in it a snapshot.
- **Time travel debugging.** Moving backwards and forwards through a complete recording of a run.
- **Rebase.** To move an analyzed program to another start address.
- **ASLR.** Address space layout randomization, which loads programs at a different address on each run.
- **Unwind.** To work out the chain of callers from the contents of the stack.
