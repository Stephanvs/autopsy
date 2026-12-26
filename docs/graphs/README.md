# Graphs

A graph shows a program as boxes joined by lines. The boxes are pieces of the program, such as blocks of instructions, functions or data items. The lines are the ways one piece leads to another. This area answers one question for a person who is studying a binary: how do these parts connect? Inside one function the answer is a picture of the branches and loops. Across the program it is a picture of who calls whom, or of which code touches which data.

The full list is in [features.tsv](features.tsv), and the evidence for each row is in [sources.tsv](sources.tsv).

## Measure functions

Use `gut metrics gcd` on the Linux x86-64 control flow sample. Its 46 bytes form four basic blocks with four edges and cyclomatic complexity 2. One function calls `gcd`, which calls no other function. Repeated calls to one destination count once. A recursive call counts the function itself.

Run `gut --json metrics --limit 50 > metrics.json` for a page of functions in address order. Each row contains address, name, byte size, blocks, edges, complexity, callers and callees. Use the returned `more` address with `--after`. If a graph cannot be built, the page shows `unknown` in its graph columns. Run `gut metrics FUNCTION` to see the reason.

## Read a call tree

```sh
gut call-tree puts --callers --depth 2
gut call-tree main --callees --depth 2 --matching puts
gut call-tree fibonacci
gut call-tree copy_twice --sites --hide free --hide malloc
```

The first command follows two paths back to `main` on the Linux x86-64 control flow sample. One passes through `countdown`, the other through `copy_twice`. Indentation shows the depth. The last command prints one recursive child even though `fibonacci` calls itself twice. Each parent lists a given neighbor once. A repeated function on another branch gets its own subtree.

Use `--sites` to keep distinct call instructions. The last column links each row to the instruction that made the call. In `copy_twice` this shows both calls to `snprintf`, at `0x100214f` and `0x100216e`. Repeat `--hide` with up to 64 names or addresses to omit functions and their branches. Hiding the root leaves an empty tree.

The default follows callees one level deep. Set `--depth` from 1 to 64. `--matching` filters names by a case-sensitive substring while the walk continues through nonmatching functions. A row can mark a recursive call, an external function, a leaf in the chosen direction or a depth limit. The tree only includes known calls. Select another function as the root to continue from a branch.

Use `--json` for linked addresses and names. `--limit` accepts 1 to 1,000 rows. Pass the returned `more` cursor to `--after` with the same tree options. Narrow the depth if the walk exceeds its work limit.

### Explore calls in an offline report

Run `gut export html main --callees > calls.html` on the control flow sample. Open the file, select `main` and press **Alt+L** or choose **Calls** in the code pane. Switch between **Callers** and **Callees**. Each row represents one call instruction to a destination. Expand `fibonacci` to see both recursive calls, or expand `copy_twice` to see where it calls `snprintf` twice.

The tree follows the function you visit. Clear **Follow code** to hold the root still while navigating. **Use as root** pins the selected function instead. On an import, it opens the incoming calls. **Full names** shows recovered prototypes or library names when available.

Use the up and down arrows to select a row. Right opens a branch or enters its first child. Left closes a branch or returns to its parent. **Enter** opens the selected function, **Shift+Enter** goes to the call instruction and **Target** opens the function receiving the call. For example, in the callers of `gcd`, selecting `main` lets you open `main`, visit its instruction at `0x1002267` or return to `gcd`.

The tree includes confirmed calls from exported instructions to functions and imports in the same report. An import has no local body. A row marked *none in export* may have other callers or callees outside this file. The report supports 65,536 distinct calls. The tree shows 100 rows per page and expands up to 64 levels or 65,537 rows including the root. Collapse another branch or choose a new root to continue.

## Draw a program call graph

```sh
gut program-graph --format json > calls.json
gut program-graph main fibonacci gcd --format svg > arithmetic.svg
gut program-graph --hide-imports --max-nodes 21 --format dot > local.dot
```

The first command includes every known function, including functions without callers. The second keeps just the named functions and the calls between them. On the Linux x86-64 `control_flow-O0` sample, `main` calls both selected functions and `fibonacci` has two distinct calls to itself. Select `gcd` alone to see one node without edges.

Names and interior addresses resolve to function entries. Gutted keeps the first occurrence of each entry and accepts up to 1,000 arguments. If a local stub and an imported function share a name, use the address to select the intended one. A call through a known stub points to the imported function.

`--hide-imports` omits imported nodes and calls to them. Local stubs remain visible. Set `--max-nodes` from 1 to 65,536 to refuse graphs over a chosen size. Existing graph work and format limits still apply. The [graph formats and layouts](#draw-a-graph) work here too.

## Draw a graph

Open the [sample project](../cli.md#what-it-looks-like) and choose a function by name or by an address inside it.

```sh
gut graph flow gcd --format svg > gcd.svg
gut graph flow gcd --format matrix > gcd.matrix
gut graph flow gcd --format dimacs > gcd.gr
gut graph flow countdown --format json --layout layered
gut graph calls countdown
gut graph callers puts --format csv
gut graph neighborhood copy_twice --depth 2 --format svg > calls.svg
gut graph refs-from 0x1001e43 --depth 2 --format json
gut graph refs-to puts --depth 2 --format svg > references.svg
```

`flow` groups instructions into basic blocks. A returning call normally stays inside its block. Add `--split-calls` to start another block at the next instruction. An unresolved computed jump gets an explicit unknown target. The command reports an error for instructions with delay slots.

`calls` follows calls out of a function. `callers` traces them back to the functions that made them. `neighborhood` does both, starting each walk at the selected function. Use `--depth N` to follow 1 to 64 levels in each direction. The default is one level. For example, `gut graph callers puts --depth 2` includes `main` because it calls `countdown`, which calls `puts`.

Each edge carries the address of the call instruction. Recursive calls can lead back to the same node. Calls through an import stub normally point to the imported function. An unresolved branch or indirect call can leave a call site out of the graph.

`refs-from` starts at one instruction or data item and follows the addresses it uses. `refs-to` follows incoming references while keeping the arrows in their original direction. Both accept the same depth range as call graphs. In the example, the call at `0x1001e43` reaches a stub. A second step shows the data slot the stub reads and its jump to `puts`. Edges keep separate operands and distinguish calls, jumps, reads, writes and pointers.

Call and reference graphs allow up to 10,000 edges and 65,536 lookup steps. Call graphs allow 4 MiB for node and edge labels together and scan at most 1,048,576 body parts or stubs per direction. If a graph reaches a limit, use `gut references` to read the links in pages.

The command writes DOT by default. Choose `--format svg` for an image, `json` for nodes and edges, `csv` for an edge list, or `adjacency` for one CSV row per node. The other formats are `graphml`, `gml`, `gdl` and Gutted's own `text` format.

Use `matrix` for a square matrix of directed edge counts. Each row represents a source node, each column a destination, in the same order as the JSON nodes. `dimacs` writes a DIMACS shortest-path file with a `p sp` header and one unit-cost arc per edge. Node numbers start at 1. Both formats preserve self-loops and parallel edges and omit names. The matrix allows up to 2,000 nodes, and both formats allow up to 400,000 edges within the graph construction limits above.

`--layout` accepts `layered`, `tree`, `radial`, `circle` or `force`. SVG uses the layered layout by default. JSON includes coordinates and routes only when you request a layout. Use `--format json` to get the graph itself. The global `--json` option wraps the exported text in a normal command response.

## What it covers

- **Blocks and control flow.** Splitting code into basic blocks, joining them into a control flow graph, and labeling each edge with the kind of flow that it stands for.
- **Subroutine models.** Different rules for where one subroutine ends when several of them share code.
- **Graph algorithms.** Dominators, reachability, loops, node ordering, and measures of each function such as its complexity.
- **Call and reference graphs.** The whole program, the neighborhood of one function, or the references to and from one address, with ways to add and remove nodes.
- **Data, type and class graphs.** Objects in memory joined by their pointers, types joined by the types they use, and classes joined by inheritance.
- **Intermediate code graphs.** The control flow and the data flow that the decompiler works on.
- **Path finding.** Every chain of calls between two functions, with required stops, banned functions and limits.
- **Call trees.** The callers and callees of a function as rows that open and close.
- **Layouts.** Rules that give each node a position and each edge a route.
- **Reading a graph.** Zoom, overview map, selection, filters, groups, colors and hints.
- **Export and scripting.** Graph file formats, graph files written without a window, and the ways a script can add commands, hints and a layout to a graph that it shows.
- **Flow arrows.** Arrows next to the text listing that show where jumps go.

## How Ghidra does it

Ghidra starts from a block model. A block model is a set of rules that divides code into address ranges. The basic block model starts a block at every label and ends it at every jump, call or return. Four subroutine models build on the same idea and disagree about two things: how many entry points a subroutine may have, and whether two subroutines may share code. All four agree when a function has a single entry and shares nothing.

There are two separate families of graph window.

- **Visual graphs** are built into the tool. The Function Graph, the Function Call Graph and the Data Graph belong to this family. They share a main view, a satellite view, and the same zoom rules. The Function Graph puts a small live listing in each node, so a person can edit code there. The nested code layout asks the decompiler for the structure of the source and indents the blocks to match.
- **Program graphs** are generated on request from the current selection, then sent to the active graph service. One service shows the graph in a window with many layouts. Another writes it to a file. Extensions can add more services.

A program graph carries a graph type, which is a list of the node kinds and edge kinds it may contain. Colors, shapes and filters are attached to those kinds and not to single nodes.

The Function Graph can also highlight paths. A person picks a mode, such as flow that depends on this block or loops through this block, and the view marks the matching edges on click or on hover. Three separate graphs come from the decompiler: its control flow, its data flow, and the two combined.

## How IDA does it

IDA treats the graph as one of three modes of the disassembly window. Text, graph and proximity view all show the same cursor, and one key switches between text and graph. Graph view shows the current function. Proximity view shows the functions and data around the current address.

A layout that a person edits becomes a custom layout and is stored in the database, as are the node groups. IDA does not discard a custom layout by itself. If comments make a node larger, the nodes can overlap until somebody asks for a new layout.

IDA 9.2 replaced the older external graph viewer with the Xref Graph. Its nodes are code, data and imports, and its edges are read, write, offset and code references. It starts small and grows as a person adds references. The nodes move under a force layout until they settle, or a person aligns them into layers. Named graphs are saved in the database and sorted into folders.

Pathfinder searches the same reference graph. It takes an ordered list of stops and a list of banned functions, then solves each leg on its own. The result appears as a list, a graph and a tree. It works on whole functions, so it says which functions refer to which. It does not prove that a value or an instruction can travel that route.

The two tools differ in three ways that matter here:

- **Calls inside blocks.** Ghidra's blocks end at a call. IDA's flow chart keeps going past a call unless a flag asks for the split. The same function therefore has different block counts in the two tools.
- **Where the effort goes.** Ghidra has more layouts, more export formats and more ways to highlight flow inside a function. IDA has more ways to explore references, search for paths and keep the results.
- **What a saved graph is.** Ghidra keeps view changes for each function. IDA keeps those too, and also keeps reference graphs as named objects.

## What this means for Gutted

The core has to hold these facts:

- Blocks with their address ranges, their role, and their edges with a flow type and a source instruction.
- Functions, with a rule for shared code, and references with a kind.
- Saved graph state: groups, colors, node positions, named graphs and path searches. Saved state needs keys that survive a change to the code, such as addresses, because node numbers change on every rebuild.

This area depends on disassembly for instructions, on analysis for function boundaries and switch targets, and on search for cross-references. The intermediate code graphs depend on the decompiler. Breakpoint marks, executed blocks and the branch about to be taken belong to [debugging](../debugging/features.tsv). The programming interface that builds a graph from code belongs to [scripting](../scripting/features.tsv).

One graph type can serve every graph in this area: nodes and edges with a kind and a set of attributes. Layouts, filters, algorithms and exporters then need to be written only once. The command line and the MCP server can use that graph as data long before there is a window to draw it in, so most rows belong to the core.

The hard parts are these:

- **Path search can explode.** The number of routes between two functions grows very fast. Report the set of nodes that lie on some route, and the shortest route, before listing routes one by one. Every search needs a limit and a way to cancel.
- **Layered layout is a large piece of work.** It has four steps: remove cycles, assign layers, order each layer, and route edges around nodes. Each step has several known methods, and poor edge routing makes a correct graph hard to read.
- **Large graphs need limits from the start.** Both tools cap the number of nodes and warn when a graph passes the cap.
- **Graphs go stale.** An edit to the code can change the blocks. The graph has to notice, and it has to keep the groups and colors of the blocks that did not change.

A sensible order to build in:

1. Basic blocks, edges with flow types, and the function control flow graph as data.
2. DOT and JSON export, so that people can look at results with existing tools.
3. Reachability, dominators and loops.
4. The call graph, call trees, and graphs of references to and from an address.
5. Call path search with stops, exclusions and limits.
6. Layered layout with edge routing, then the tree and force layouts.
7. Intermediate code, data and type graphs, once the areas they depend on exist.
8. The interactive view: zoom, selection, groups, highlighting and saved state.

## Terms

- **Basic block.** A run of instructions that is entered only at the top and left only at the bottom.
- **Call graph.** A graph with a node for each function and an edge for each call.
- **Control flow graph.** A graph of the basic blocks in one function and the possible moves between them.
- **Delay slot.** An instruction placed after a branch that the processor still runs before the branch takes effect.
- **Dominator.** Block A dominates block B when every path from the entry to B passes through A.
- **Fall-through.** Flow that continues to the next instruction, for example when a conditional jump is not taken.
- **Force-directed layout.** A layout that simulates pull along edges and push between nodes until positions settle.
- **GDL.** Graph description language, the text format for graphs that IDA writes.
- **Layered layout.** A layout that places nodes in rows so that most edges point the same way.
- **Proximity view.** IDA's name for a graph of the functions and data near one address.
- **Thunk.** A small function that does nothing except jump to another function.
- **Xref.** Short for cross-reference, a recorded link from one address to another.
