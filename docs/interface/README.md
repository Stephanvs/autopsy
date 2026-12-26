# Interface

The interface area covers everything between the analysis results and the person who reads them: windows, tables, the hex view, overview bars, themes, keyboard control, printing, and help. It answers one question for a person who is studying a binary. How do I see the facts I need, side by side, and act on them without losing my place? Some rows here are pure drawing. Others, such as filters and byte formats, are logic that a command line tool needs as well.

The full list is in [features.tsv](features.tsv).

## Browse an offline report

```sh
gut export html gcd main --callees > control-flow.html
```

Open the file in a browser with JavaScript enabled. The report contains the selected code and needs no server or network connection. It is a read-only snapshot. Export again after changing the project.

- Choose **Functions**, **Strings** or **Imports**. Press `/` to filter the list and Enter to open the first match. J and K move between matches. Escape clears the filter and highlights. The arrows above a long list page through 100 results at a time.
- Click a line or an operator such as `%` in `gcd` to highlight the corresponding instructions. Click an instruction to follow the link back. A local variable highlights its other occurrences on the displayed page. Some expressions have only one recorded origin, and some instructions have no matching statement.
- Click a brace, bracket or parenthesis in the pseudocode. **Match** (Alt+M) goes to its partner. **Outer** (Alt+U) goes to the opening symbol of the enclosing pair. Symbols in comments and quoted text are ignored. Matching stops with a warning above 8,192 delimiters on one page or 131,072 in one function.
- Use **Code**, **Split** or **Assembly** to choose the layout. Clear **Sync lines** to read the panes independently. Turn on **Bytes** to see instruction encodings.
- Follow underlined names, branch targets and caller addresses inside the export. Browser Back and Forward retrace those jumps. An amber dot marks a function with a warning, a missing decompilation or a truncated listing. Read the message in the affected pane.
- Add `--bookmarks` to include [bookmarks](../search/README.md#bookmark-a-place) at displayed addresses. Use the bookmark menu to jump to a marked line. Project comments, source locations and names can appear even when bookmarks are omitted. Review the file before sharing it.

For a whole project use `gut export html --limit 25`. The page shows the command to continue when more functions remain. The [assembly](../loading/README.md#export-assembly) and [pseudocode](../decompiler/README.md#export-pseudocode) budgets apply independently. Both panes stop at the same function. The viewer shows up to 400 lines per pane at once. The arrow buttons in a longer pane move between pages.

`gut --json export html` returns the report data. Each function pairs its listing with recovered text and warnings or a reason pseudocode was unavailable. Token offsets count UTF-8 bytes.

To check the viewer with an installed Chromium browser and a built copy of Gutted, run `python tools/check_report.py PATH_TO_GUT PATH_TO_CHROMIUM` from the repository root. The test uses a temporary project and browser profile.

### Follow a string to its users

Open [the optimized control flow sample](../../samples/bin/linux-x86_64/control_flow-O2) in a fresh project folder and run `gut export html > optimized.html`. The compiler stripped the local function names. In **Strings**, search for `%s%s` and select the result. The viewer highlights the instruction at `0x1001c73` in `function_1001c20`. Follow the **used by** link at the top of the assembly to see the jump from `main` at `0x1001f89`. Browser Back returns to the string use.

Each result shows the literal beside the start of its storage, then the function beside the instruction that uses it. You can filter by text, function name or address. A compiler can reuse the end of one string for another. Here `%s` and `%s%s` share storage at `0x100054f`. Search for the operand address `0x1000551` to find the shorter string.

The list covers string previews in the exported assembly. Long previews can be cut short. Use `gut list strings` for the whole project, including strings with no known users. To include a function and its callees, export with `gut export html FUNCTION --callees`.

### Follow an import to its callers

In the same optimized report, choose **Imports** and search for `snprintf`. Two calls in `function_1001c20` lead to the same local stub at `0x1002060`. Select the first call to see the instruction at `0x1001c6e` or the second to see `0x1001c8a`. The stub has its own row for the jump to the imported function. Follow **used by** back to `main` at `0x1001f89`.

The filter accepts a name, library, ordinal, version, address or calling function. The report lists uses visible in the exported instructions, including calls through a recognized stub outside the selection. Run `gut list imports` for the whole project's import table.

### Inspect unexplained bytes

Run `gut export html --coverage > coverage.html` on the optimized x86-64 control flow sample. Select **Coverage**. The report counts 1,904 bytes in executable regions. Functions account for 1,693 bytes and padding accounts for 135. The remaining 76 bytes fall in seven ranges in `.plt`.

Expand `.plt` and select **Preview instructions** for the first range, `0x1002030` through `0x100203f`. It decodes as `PUSH`, `JMP` and `NOP`. The report reads the bytes in order, even after a jump. Follow the link at `0x1002040` to see the next listed function.

The preview shows whether analysis marked the first byte as code and whether the bytes match a known function start pattern. In this example neither check finds evidence of a function. Data can also decode as instructions. Opening the preview leaves the analysis unchanged.

Each preview reads up to four instructions from the first 64 file-backed bytes. It stops at a change in processor mode or code marking and explains why it stopped. To inspect the start of the range in the terminal, run `gut disassemble 0x1002030 --bytes --count 1`.

Coverage describes the whole project, even in a report that shows just one function. It uses the same counts as `gut list coverage`. Each collapsed range shows up to 16 file-backed bytes. The viewer reports omissions beyond 1,000 regions or 1,000 ranges. Omit `--coverage` to keep these details out of the report.

## What it covers

- **Windows and layouts.** Panels sit beside each other, share a space as tabs, or live in their own window. A person can save an arrangement and load it again.
- **Linked views.** Address-based views follow each other, so a click in the hex view moves the listing.
- **Tables and trees.** Functions, names, strings, and search results all appear as lists. Sorting, filters, column choice, copying, and folders work the same way in each of them.
- **The hex view.** Memory appears as rows of byte values and text, in several number formats and character sets, with editing in place.
- **Copying and printing.** Selected code or data goes to the clipboard in a chosen format, or to a printer.
- **Overview and margins.** A colored strip shows the whole address space. Marks beside each line show bookmarks, breakpoints, and changes, and the current line can have its own color.
- **Themes and fonts.** Colors, icons, and fonts come from a theme that a person can edit and share.
- **Commands and keyboard.** A palette runs any command by name, and an editor changes every shortcut.
- **Messages, settings, and help.** This group holds the message log, progress, error details, the settings dialog, switches for new features, and the manual.

Neighboring areas own some things that a person might look for here. Text in the listing, hover windows with code, address colors, and the notepad belong to [disassembly](../disassembly/README.md). Jumps, bookmarks, and highlighting belong to [search](../search/README.md). Consoles, deep links, and byte formats that an extension adds belong to [scripting](../scripting/README.md). The map of randomness that helps to spot packed data belongs to [malware](../malware/README.md).

## How Ghidra does it

Ghidra is a set of windows called tools. A tool is a saved list of plugins with its layout and options. The Project Window holds a Tool Chest with an icon for each saved tool, and the Code Browser is the one most people use. A person can create an empty tool, add plugins to it, and export the result as an XML file. Tools that run at the same time can be connected. One tool then sends events, such as a cursor move or a new selection, and the other one responds. Workspaces group running tools the way virtual desktops do.

Inside a tool, each panel is a dockable component with its own title bar, toolbar, and menu. The main views follow each other. A snapshot is a copy of a view that stays where it is and keeps its own navigation history.

Most tables and trees support the same set of features. The text filter has a strategy, such as contains, starts with, or regular expression, and options for wildcards, inversion, and several terms. A second kind of filter tests typed column values. It knows that a size is a number and a date is a date, so it can express "at least 80" or "between these two days". Column filters can be saved by name. Ghidra also discovers extra columns that any table with a matching row type can show.

The Byte Viewer treats each format as a separate view. Hex, characters, octal, binary, and wider integers can stand next to each other over the same bytes. Two of the views show no values at all. One marks bytes that form a valid address, and the other marks bytes that are still undefined.

Themes work through indirection. Code never names a color. It names an identifier such as `color.bg.listing`, and the theme supplies the value. A value may refer to another identifier, so one edit can change a whole group. When Ghidra builds the active values it starts from the widget library, adds the application defaults, then the dark defaults for a dark theme, and finally the overrides of the theme.

Overview bars sit at the right edge of the listing. One colors each address by what is there, and another colors it by entropy. Several can be visible at once. Navigation markers in the same place repeat the marks of the left margin for the whole view.

## How IDA does it

IDA has one main window for one database. Its panels are called subviews, and they fall into three groups. Listings are generated text, such as the disassembly, the hex view, and pseudocode. Choosers are tables. The rest have a form of their own, such as the graph view.

An arrangement of subviews is a desktop. IDA stores one desktop in the database and loads it when the database opens. Another one, also in the database, loads when the debugger starts. A person loads named desktops by hand.

Any two address-based views can be synchronized from their context menu. Functions, names, imports, types, and several other lists can switch from a flat table to folders.

Typing in a list filters it. The first key goes to the filter bar at the bottom, unless the key is bound to a command. A person can switch the filter to whole words, a regular expression, or fuzzy matching. Separate filter rules can include, exclude, or color rows.

Themes are CSS files. A theme imports the `_base` theme and states what differs. When a person changes a color in the dialog, IDA leaves the theme file alone and writes the change to a `user.css` file in the user's own settings folder. The same CSS can restyle every widget, because the Qt library that draws the interface reads it directly.

The navigation band is one strip for the whole address space. It zooms with the mouse wheel and offers fixed scales between 1 and 16,384 bytes. The function list uses the same colors, so a library function looks the same in both places.

Earlier versions of IDA also had a text interface for terminals. Version 9.2 removed it, so work without a window now goes through batch runs or the idalib library.

The two products make different bets. Ghidra exposes its building blocks and lets a person assemble several cooperating windows. IDA offers one window with fixed blocks and puts its effort into how fast a person can reach them.

## What this means for Gutted

The core has to hold these facts, because every front end needs them:

- A table model with typed columns, stable row identities, and an address for each row that has one.
- Filters and sort orders as data, so that the same expression works in a command, in an MCP request, and in a window.
- Byte formats and character decoding as functions from bytes to text.
- A list of commands with a name, a description, and a test that says when each one applies.
- Marks and overview colors as address ranges with a kind, not as pixels.
- Tasks that report progress and stop on request.
- Settings with a type, a default, and a description.

Only the graphical interface needs panels, themes, fonts, and shortcuts. It should read the lists above and add no analysis logic of its own.

This area depends on most of the others for content. It needs the memory map from loading, items and functions from disassembly, names from symbols, and the undo history from collaboration.

Three parts are hard. Long lists must stay responsive while analysis changes them, so rows have to load in the background and stale lists have to say so. Text views must work with a screen reader, which is difficult to add later because these views draw their own text. Shortcuts need a clear rule for which command wins when two of them apply.

A sensible order to build in:

1. The table model with sorting, filters, and CSV output. The command line can use it at once.
2. The hex dump with number formats and text encodings, also for the command line.
3. The command list, tasks with progress, and the message log.
4. A window with dockable panels, a listing, a hex view, linked positions, and tables.
5. The command palette and the shortcut editor, which both read the command list.
6. Themes with named colors. Use the names from the first window on, because replacing fixed colors later means touching every view.
7. Overview bar, margin marks, saved layouts, and printing.

Start accessibility and keyboard control with the first window. Ghidra had to add both to finished components, and its help still lists known limits.

## Terms

- **Chooser.** IDA's word for a list view with rows that a person can sort, filter, and act on.
- **Command palette.** A dialog that finds commands by name and runs them.
- **Desktop.** In IDA, a saved arrangement of windows.
- **Dock.** To attach a panel to a place inside the main window.
- **Entropy.** A number that says how evenly byte values are spread. Compressed and encrypted data score high.
- **Hex dump.** A view of raw memory as rows of hexadecimal byte values with the matching text.
- **Listing.** The scrollable text of a program, with one line for each instruction or data item.
- **Look and feel.** In Java programs, the style in which standard controls are drawn.
- **Overview bar.** A narrow strip that shows the whole program in color. IDA calls it the navigation band.
- **Snapshot view.** In Ghidra, a copy of a view that does not follow the other views.
- **Subview.** In IDA, any panel inside the main window.
- **Tool.** In Ghidra, a window with a chosen set of plugins and its own layout.
