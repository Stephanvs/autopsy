# Interface

The interface area covers everything between the analysis results and the person who reads them: windows, tables, the hex view, overview bars, themes, keyboard control, printing, and help. It answers one question for a person who is studying a binary. How do I see the facts I need, side by side, and act on them without losing my place? Some rows here are pure drawing. Others, such as filters and byte formats, are logic that a command line tool needs as well.

The full list is in [features.tsv](features.tsv).

## Browse an offline report

These examples use the [unoptimized Linux x86-64 control flow sample](../../samples/bin/linux-x86_64/control_flow-O0). From the repository root, open the sample once and export two functions with their callees.

```sh
gut open samples/bin/linux-x86_64/control_flow-O0
gut --project control_flow-O0 export html gcd main --callees --syntax > control-flow.html
```

Open the file in a browser with JavaScript enabled. The report contains the selected code and needs no server or network connection. It is a read-only snapshot. Export again after changing the project. Omit `--syntax` for a smaller report without the tree.

- Choose **Functions**, **Strings** or **Imports**. Press `/` to filter the list. The arrow keys follow matches as you type. The arrows above a long list page through 100 results at a time.
- Click a line or an operator such as `%` in `gcd` to highlight the corresponding instructions. Click an instruction to follow the link back. Some expressions have only one recorded origin, and some instructions have no matching statement.
- Click a brace, bracket or parenthesis in the pseudocode. **Match** (Alt+M) goes to its partner. **Outer** (Alt+U) goes to the opening symbol of the enclosing pair. Symbols in comments and quoted text are ignored. Matching stops with a warning above 8,192 delimiters on one page or 131,072 in one function.
- Use **Code**, **Split** or **Assembly** to choose the layout. Clear **Sync lines** to read the panes independently. Turn on **Bytes** to see instruction encodings.
- Follow underlined names, branch targets and caller addresses inside the export. Press G to [jump to code](../search/README.md#jump-to-code) or Alt+V to revisit earlier jumps and selections. Browser Back and Forward still work for links.
- Choose **Calls** or press Alt+L to [explore callers and callees](../graphs/README.md#explore-calls-in-an-offline-report). Select a row and press Shift+Enter to jump to the instruction that made the call.
- Check **Mark as read** to tint the function in the list and both code panes. Uncheck it to clear the mark. The marks follow function addresses through searches, sorting and navigation. Reloading the report clears them.
- An amber dot marks a function with a warning, a missing decompilation or a truncated listing. Read the message in the affected pane.
- Add `--bookmarks` to include [bookmarks](../search/README.md#bookmark-a-place) at displayed addresses. Use the bookmark menu to jump to a marked line. Project comments, source locations and names can appear even when bookmarks are omitted. Review the file before sharing it.

For a whole project use `gut export html --limit 25`. The page shows the command to continue when more functions remain. The [assembly](../loading/README.md#export-assembly) and [pseudocode](../decompiler/README.md#export-pseudocode) budgets apply independently. Both panes stop at the same function. The viewer shows up to 400 lines per pane at once. The arrow buttons in a longer pane move between pages.

`gut --json export html` returns the report data. Each function pairs its listing with recovered text and warnings or a reason pseudocode was unavailable. Token offsets count UTF-8 bytes. Each entry in `calls` gives the calling function, instruction site and destination. The `file_offsets` ranges map exported instruction starts back to the original file. For a listed address between `start` and `last` inclusive, add its distance from `start` to `file`. Gaps between instructions need not be mapped.

To inspect the memory behind a line, run [`gut dump gcd --count 16 --marks`](../cli.md#inspect-program-and-file-bytes) in the original project. Use `gut dump "file-offset(gcd)" --count 16` to compare it with the original file.

### Preview a call or a number

In `main`, hover over the call to `gcd` or press Tab until the link has focus. The preview shows the destination, the recovered signature and the first lines of the function. In the assembly for `gcd`, preview the **used by** address `0x1002267` to see the `CALL gcd` instruction in `main`. Branch previews start at the target instruction. If pseudocode is unavailable, the viewer uses assembly from the export.

Try the argument `84` in `main`. Its preview shows `0x54`, `0o124`, `0b1010100` and the ASCII character `T`. Integer previews preserve all 64 bits and skip the instruction byte column. Press Escape to dismiss a preview.

**Half**, **Float** and **Double** read the same bits as 16-, 32- and 64-bit IEEE 754 numbers. For example, `0x3e00` as Half and `0x3fc00000` as Float both give `1.5`. Half shows the exact decimal value of every finite reading, including `-0.0` for `0x8000`. A **low** label means the original integer exceeded that width.

The integer table shows signed and unsigned decimal, padded hexadecimal and ASCII in both byte orders at 1, 2, 4 and 8 bytes. A star marks a width that loses information in both decimal interpretations. In the ASCII columns, `␣` represents a space and `·` a nonprintable byte.

The **Packed colors** section reads the low 16, 24 or 32 bits of the integer, most significant bits first. RGB565 expands the 5-bit red, 6-bit green and 5-bit blue channels to eight bits each. RGB24 reads `RRGGBB`. RGBA32 reads `RRGGBBAA` and BGRA32 reads `BBGGRRAA`. For example, `0x478da003` gives `#8DA003` in RGB24, `#478DA003` in RGBA32 and `#A08D4703` in BGRA32. The last two digits in each eight-digit code give the alpha channel. A checkerboard shows through transparent colors.

Negative integers use two’s complement. A star beside the format means the value fits neither the signed nor the unsigned range at that width. To read bytes in memory at an address instead, use [`gut interpret`](../types/README.md#interpret-bytes-at-an-address). With a number focused, use Page Up and Page Down to scroll a long preview.

By default, hovering takes 350 ms and keyboard focus opens the preview immediately. Code previews start with five lines. Turn the wheel over the preview to change the size by one line, or hold Shift to change it by four. Excerpts use up to 16 lines from a 16 KiB window. In **Settings**, search for `hover` to adjust the defaults, choose **Keyboard focus** or turn previews off.

### Move through code and fold blocks

Press Alt+2 to focus pseudocode or Alt+3 for assembly. The footer shows the cursor's line and column. The pane stays still when the destination is already visible.

| Move by | Keys |
|---|---|
| Character or line | ← and → move by character. ↑ and ↓ skip folded lines and cross page boundaries. |
| Screen | Page Up and Page Down move by a screen. Ctrl+↑ and Ctrl+↓ jump to the top and bottom visible lines. |
| Line or listing | Home and End go to the ends of a line. Ctrl+Home and Ctrl+End go to the ends of the current function's listing. |

Use Alt+↑ or Alt+↓ to scroll a line without moving the cursor. Alt+Page Up and Alt+Page Down move the view by a screen within the current page. Alt+5 centers the selected line. To keep some context around the cursor, choose **Settings** → **Scrolling** and set a margin of 0 to 12 lines. The viewer reduces the margin when the pane is too short.

The code cursor stays steady by default. In **Settings** → **Motion**, choose a blink cycle of 2, 1.2 or 0.8 seconds. **Reduce motion** suspends blinking, transitions and smooth scrolling. A reduced motion preference on your device also takes effect immediately. The selected cycle resumes when both settings are off.

In `gcd`, click the arrow beside the `while` loop on line 2. The next visible line is now 7. Search for `a % b;` with Alt+F to reopen the loop at the match. Following the corresponding `DIV` instruction with **Sync lines** enabled also reveals the expression.

In `copy_twice`, the arrow on line 2 folds three local declarations together. Open **Commands** and choose **Fold declarations**, **Unfold declarations** or **Unfold all pseudocode**. To start with declarations folded, enable **Fold local declarations by default** in **Settings** and choose **Apply**.

### Select lines and count addresses

Drag to select part of a line. Hold Alt and drag in either pane to select whole lines on the current page. For example, select the first two instructions of `gcd`, `PUSH RBP` and `MOV RBP,RSP`. The footer shows **2 addresses**. It counts distinct instruction addresses on every line the selection touches. One pseudocode line can refer to several instructions.

Ctrl+A or ⌘A selects the displayed code on the focused pane's current page, including lines outside the screen. Folded lines and hidden instruction bytes stay out of the selection. To copy across pages, use [Copy code](#copy-code).

Use Alt with the wheel over a code pane to scroll sideways. Pseudocode line numbers start at 1 for each function and continue across pages. To hide them, clear **Pseudocode line numbers** under **Settings** → **Reading code**, then choose **Apply**.

### Follow exact matches and pin highlights

Click `RBP` in the assembly for `gcd`. The footer counts occurrences in the current function. Alt+N moves to the next occurrence and Alt+B goes back. Both wrap, cross pages and open folded matches in the visible panes. Names and numbers match whole tokens with the same spelling and case. Underlined links still follow their targets.

Click the first assignment sign in `gcd`. Press Alt+N to step through the three assignments. The `!=` comparison stays separate, as do operators inside strings and comments.

In a qualified name such as `A::B::C`, Alt+click `B` to highlight just that component. Alt+N and Alt+B visit matching components and standalone names in the visible panes. Matching is case-sensitive and requires browser support for CSS highlights. A normal click still selects the full name or follows its link.

Click the parameter `a` in `gcd` and press Alt+H. Choose a color and select **Pin**. Repeat for `b`. Close the picker and press Escape to clear temporary highlights. Both pins stay visible. The viewer distinguishes locals by function, storage and defining instruction, so pinning `a` in `gcd` leaves `a` in `main` unchanged.

To follow a symbol across functions, open **Pinned highlights** and filter for `gcd`. Pin the symbol at `0x1001f40`. Its definition and the calls in `main` now share a color in both code panes. The picker searches all pages of the current function. It lists names with a recorded identity and skips register names.

Choose **Update** to change a color. The list below the picker lets you **Remove** one pin or **Clear all**, even after you switch functions. The tab holds up to 64 pins in six colors. Reloading or closing the report clears them.

### Copy code

Select text in one pane and press Alt+C to preview it. To copy a single identifier, click a local variable or use Tab to focus a linked name before pressing Alt+C. Choose **Function pseudocode** to include every page of the current function without line numbers.

To copy the first two instructions of `gcd`, select their assembly lines. Open **Copy** and choose **Bare instructions**. With **Only selected assembly lines** checked, the preview shows two lines.

```text
PUSH RBP
MOV RBP,RSP
```

Bare instructions keep symbolic operands but omit labels, addresses, bytes and comments. Choose **Instructions with addresses** to include the address of each instruction. **Instruction byte column (hex)** gives up to 16 bytes per instruction, one instruction per line. Clear **Only selected assembly lines** to include every instruction in the exported listing. Check the preview for a truncation warning.

Choose **Colored listing (HTML)** to keep syntax colors, labels, comments and the current byte column setting. The clipboard holds both formatted and plain text. The 8 MiB limit includes the generated markup.

Click `%` in `gcd`, then open **Copy**. **Instruction address** gives `0x1001f55`, **Function-relative address** gives `gcd+0x15` and **Original file offset** gives `file:0xf55`. A text selection uses its first linked instruction. The file option requires an original file byte at that address.

Choose **Copy** in the dialog to write the preview to the clipboard. If the browser denies access, press Ctrl+C or ⌘C to copy the selected preview. Copies are limited to 8 MiB. After a successful copy, Alt+R repeats the format on the current selection or function. A selection-only copy still requires a selection.

### Print a listing

Focus a code pane and press Ctrl+P, or choose **Print listing** in **Commands**. Preview the whole function, the current page, visible rows or selected rows. A whole function includes folded lines. Choose pseudocode or assembly, paper size, margins, a function heading and color or black text. Assembly also offers instruction bytes and labels.

Choose **Print…** to open the browser's print dialog. Browser and printer settings can override the paper and margins. If the preview exceeds 20,000 rows, 100,000 text fragments or 8,388,608 UTF-16 code units, choose a smaller range.

### Trace an expression through the syntax tree

In a report exported with `--syntax`, click `%` in `gcd` and choose **Tree** or press Alt+T. Find `Binary % [unsigned] @ 0x1001f55` in the selected node. Its children show the operands. Each variable keeps the same number throughout the tree. Choose **Assembly** to see `DIV` at that address. Open **Tree** again and choose **Pseudocode** to return to the expression.

The viewer disables a jump when the node has no matching instruction or source line. Enter prefers pseudocode and falls back to assembly. **Sync lines** also highlights the matching lines in the other pane.

- Use ↑ and ↓ to select a node. Use ← and → to fold or open it. Hold Shift to fold or open the entire branch. **Collapse all** and **Expand all** act on the whole tree.
- Press `/` in the tree and type `binary %`. The filter keeps each match's ancestors visible. Enable **Match path** and search for `while binary %` to find the remainder inside the loop. Each term can match a different node along the path.
- **Copy branch** copies the selected node and its descendants with indentation, including folded and filtered-out rows. If the browser blocks clipboard access, copy the selected text manually. For branches over 8 MiB, select a smaller branch.

The tree shows 200 nodes per page. A `Truncated` row marks omitted content, including branches that reach depth 64 or a tree that reaches 16,384 nodes. Nodes count toward the report's pseudocode limits. To inspect one function without exporting HTML, run `gut tree gcd`.

### Filter, sort and share results

In **Functions**, open the filter options beside the search box. Choose **Fuzzy** and type `ctwe` to find `copy_twice`. With **Wildcards**, `copy*ice` matches the same name. The pattern covers a whole field. A star matches any run of characters and a question mark matches one character. You can also choose **Contains**, **Starts with**, **Equals** or **Whole word** and turn on **Match case**.

Choose **Regular expression** and enter `^(gcd|main)$` to keep two exact names. Column rules accept the same [patterns as Find](#find-text-and-run-commands). A pattern matches within a field, including hidden fields such as the version of an import. Use **One phrase** if the pattern contains the delimiter for separate terms.

To find uses of `snprintf` in just one function, open **Imports**. Add a column rule that the **Function** equals `copy_twice`, then type `snprintf` into the search box. The search and the column rules both have to match. **Hide matches** reverses the result. **Highlight in place** keeps the surrounding rows visible while the arrow keys move between hits.

In **Functions**, clear the search box, add an **Address** rule and choose **Between**. Enter `0x1001f40..0x10021a0` and choose **Apply**. The range includes both endpoints, `gcd` and `main`. Address and import ordinal columns also offer **Number equals**, **At least** and **At most**. Use unsigned 64-bit decimal or `0x` hexadecimal values. A qualified address such as `external:0x42` compares by its offset, 66. A missing ordinal never matches zero.

Each list keeps its own options while the page is open. Combine up to eight column rules and up to 16 search terms. Each group can require all or any. Choose a delimiter for the terms. A wildcard pattern accepts up to 128 characters. Underlines show the first match per term in each displayed field, up to 64 matching characters for fuzzy searches. A match in a hidden field such as the import version can also bring a row into the list.

To reuse the query and its rules, open **Saved filters**, enter a name, choose **Save**, then **Apply**. To recall it, choose **Load** and **Apply**. Cancel discards changes, including deletions. Reusing an existing name requires **Replace**. Each list holds up to 16 filters in the open tab. Closing or reloading the report clears them.

**Remember this filter** is off by default. Check it and choose **Apply** to keep this list's active search and rules in browser storage for this report path. Later search edits also persist. Anyone using the same browser profile could see those terms when reopening the file. The HTML file stays unchanged. Uncheck the option and choose **Apply** to forget this list's filter. **Functions**, **Strings** and **Imports** each have their own setting.

If a remembered filter hides the open function, **Show all** temporarily reveals it. **Resume filter** restores the list. When browser storage is unavailable, edits last only in this tab. An invalid search or one longer than 4,096 characters leaves the last valid browser copy intact.

**Sort** orders the whole list before paging. Add columns to break ties and choose the direction for each. Addresses keep all their bits and names sort `item 2` before `item 10`. **Original order** followed by **Apply** clears the sort.

Choose **Remove**, select the rows you want to set aside, then choose **Done**. You can also press Delete on a focused result. Navigation, copying and CSV export skip removed rows. **Undo** brings back the last row you removed. **Restore all** brings back every row in the current list. Functions, strings and imports have separate lists. Reloading the report clears all removals.

**Copy / CSV** previews the current row, selected row numbers or all results, including later pages. Count from 1 in the filtered and sorted list. For example, `2, 4-6, 9` selects five rows. Overlapping ranges include each row once in display order. When highlighting in place, all results include the surrounding rows. Leave one column checked on the current row to copy a single cell.

Clipboard text uses tabs and optional headings. If the browser denies clipboard access, the viewer selects the text for manual copying. CSV always includes headings. Formula-like values start with an apostrophe to keep spreadsheets from evaluating them. Both formats stop at 8 MiB and ask you to narrow the selection.

### Find text and run commands

Press **Alt+F** in `gcd` and type `a % b;`. The match spans several syntax tokens. Click `%` to check the associated instruction. Find searches one line at a time across every page of the visible panes in the current function. It skips hidden instruction bytes. Use **Aa** to match case. A search accepts 256 UTF-16 code units and shows the first 4,096 non-overlapping matches. Browsers without the CSS Highlight API mark matching lines.

Turn on `.*` to search by regular expression. Try `return\s+a;` in `gcd`. Groups, alternatives, character classes, Unicode properties, anchors and greedy or lazy repeats work within a line. Empty matches are skipped. Backreferences and lookaround are unsupported. Each repeat bound is at most 256. If a pattern exceeds the work limit, simplify it or search a single pane. Turn off the same button to search for literal punctuation again.

**Commands** lists the actions currently available in the report. Type part of a name or shortcut, then use the arrows and Enter. Reopen the list to repeat the most recent available action. A command that needs a selection, a bookmark or project coverage appears when that information is available.

Press **F1** while a code pane, result, dialog or command has focus. Press **Esc** to return to the same control. If the browser reserves F1, choose **Help for current view** in **Commands**.

Hover over a button to read its action or shortcut. To turn off these hints for the tab, open **Settings**, clear **Show button tooltips** and choose **Apply**. Screen reader labels remain available.

Choose **Markers** beside the code to see the legend for warnings, Find matches, pinned names and any exported bookmarks. Clear a checkbox to hide that symbol in both margins. **Show all** restores the markers. The underlying text and highlights stay in place.

Choose **Calculator** and enter `gcd+0x15`. The result is `0x1001f55`. Choose **Go to result** to see the division. Use `$` for the current address, `function::label` for a local assembly label and double quotes for names containing spaces. Names are case-sensitive and addresses must be in main memory. Single quotes pack up to eight printable ASCII characters into an integer. Try `'AB'` and compare the two byte orders.

Type `gc` to see matching names. Choose a suggestion with the arrow keys and press Enter to insert it, or click it. The calculator quotes names when needed and keeps the rest of the expression. Esc closes suggestions.

The calculator accepts decimal, hexadecimal, octal and binary integers. Arithmetic must stay between −2⁶³ and 2⁶⁴−1. Division rounds toward zero. Bitwise operations use unsigned 64-bit words. Shift counts run from 0 to 63. Expressions allow 256 characters and 32 levels of nesting.

| Task | Keys |
|---|---|
| Open Commands | Alt+P or `?` |
| Filter results | `/`, then ↑ or ↓ to follow matches. Enter accepts the current match or opens the first one. |
| Move outside the filter | J advances and K goes back |
| [Jump to code or revisit a selection](../search/README.md#jump-to-code) | G opens **Go to**. Alt+V opens **Visit history**. |
| Find in code | Alt+F, then Enter or Shift+Enter to cycle through matches |
| Switch panels | F6 and Shift+F6 cycle through visible panels. Alt+1, Alt+2 and Alt+3 focus results, pseudocode and assembly. Alt+4 returns to the previous panel. |
| Follow a bracket | Alt+M goes to the matching bracket and Alt+U to the enclosing pair |
| Follow or pin highlights | Alt+N advances and Alt+B goes back. Alt+H opens the picker for the selected name or focused link. |
| Copy code | Alt+C previews the copy. Alt+R repeats the last format. |
| Print a listing | Ctrl+P with focus in a code pane |
| Browse a call tree | Alt+L opens **Calls**. Enter opens a function and Shift+Enter opens the call site. |
| Open the syntax tree | Alt+T in a report exported with `--syntax` |
| Toggle full screen | Alt+G or the **Full screen** button in the header, when supported by the browser |
| Change the focused view's text size | Alt+= increases, Alt+− decreases and Alt+0 resets |
| Dismiss a preview, dialog or Find | Escape. Outside those controls it clears the quick search and selection. Column rules stay in effect. |

### Customize the report

Open **Settings** and type `assembly font` to narrow the controls. Try a larger font or more space between lines. You can change results, pseudocode and assembly independently. Choose **Light**, **Dark** or **Use system setting** and adjust syntax colors in the active palette. Preview changes immediately, reset one color or a whole group, then **Apply** to keep the preview in this tab or **Cancel** to restore the previous settings.

Use **Export theme** to save colors and text settings. Preview and line number options last until you reload or close the tab. **Import theme** previews a UTF-8 JSON file up to 16 KiB. For example, save this as `gutted-theme.json` and import it in another report.

```json
{
  "version": 1,
  "mode": "system",
  "light": { "Keyword": "$Type" },
  "dark": { "Keyword": "#89abcd" },
  "views": { "source": { "size": 20, "spacing": 16 }, "functions": { "size": 17 } }
}
```

Only `version` is required. Omitted values come from the built-in defaults. Select **Import over the current theme** to keep existing choices for omitted values. Circular and unknown references reject the whole file.

Colors can use `#RRGGBB` or refer to another color in the same palette with `$`. Valid names are `Keyword`, `Type`, `Text`, `Number`, `Comment`, `Address`, `Variable`, `Parameter`, `Global`, `CursorFocused` and `CursorUnfocused`. The **Local** color uses the key `Variable`. Cursor colors require browser support for CSS highlights.

Each view accepts a font from the menu, a size from 10 to 28 and spacing of 4, 10 or 16. Use `source` for pseudocode, `assembly` for the listing and `functions` for results. The `strings` and `imports` lists inherit result settings until you override them. To follow the pseudocode font in assembly, set `"assembly": { "font": "$source.font" }` inside `views`. A linked setting follows its target until you edit it directly.

### Follow a string to its users

Open [the optimized control flow sample](../../samples/bin/linux-x86_64/control_flow-O2) in a fresh project folder and run `gut export html > optimized.html`. The compiler stripped the local function names. In **Strings**, search for `%s%s` and select the result. The viewer highlights the instruction at `0x1001c73` in `function_1001c20`. Follow the **used by** link at the top of the assembly to see the jump from `main` at `0x1001f89`. Browser Back returns to the string use.

In the pseudocode for `main`, click `label_10` in a `goto` statement to reach its definition. Press G and enter `main::label_36` to preview another label. These links use the byte offsets of `Label` and `LabelRef` tokens in the current function. They work even when no instruction address is available for the label.

Each result shows the literal beside the start of its storage, then the function beside the instruction that uses it. You can filter by text, function name or address. A compiler can reuse the end of one string for another. Here `%s` and `%s%s` share storage at `0x100054f`. Search for the operand address `0x1000551` to find the shorter string.

The list covers string previews in the exported assembly. Long previews can be cut short. Use `gut list strings` for the whole project, including strings with no known users. To include a function and its callees, export with `gut export html FUNCTION --callees`.

### Follow an import to its callers

In the same optimized report, choose **Imports** and search for `snprintf`. Two calls in `function_1001c20` lead to the same local stub at `0x1002060`. Select the first call to see the instruction at `0x1001c6e` or the second to see `0x1001c8a`. The stub has its own row for the jump to the imported function. Follow **used by** back to `main` at `0x1001f89`.

The filter accepts a name, library, ordinal, version, address or calling function. The report lists uses visible in the exported instructions, including calls through a recognized stub outside the selection. Run `gut list imports` for the whole project's import table.

### Inspect unexplained bytes

Run `gut export html --coverage > coverage.html` on the optimized x86-64 control flow sample. Select **Coverage**. The report counts 1,904 bytes in executable regions. Functions account for 1,693 bytes and padding accounts for 135. The remaining 76 bytes fall in seven ranges in `.plt`.

To see why Gutted identified a particular function, select `main` in the listing, open **Coverage** and expand **Function entry evidence**. The constants pass found a pointer at `0x100194d` and recorded `main` at `0x1001cc0`. Follow the pointer link to the startup code. Reopen **Coverage** to inspect the function you just reached. References outside the export appear as plain addresses.

The heading and incoming references follow the current function. The counts cover all its incoming calls and pointers, including rows omitted from the report. An analysis unit can record several references and one entry claim. The report includes up to 20 rows per function and 1,000 across all functions. If the list is incomplete, use the displayed [entry-evidence command](../analysis/README.md#explain-a-function-entry) in the original project to continue. An unavailable result means the analysis or reference scan could not supply a complete count.

Expand `.plt` and select **Preview instructions** for the first range, `0x1002030` through `0x100203f`. It decodes as `PUSH`, `JMP` and `NOP`. The report identifies a computed jump at `0x1002036`. The preview continues in byte order, so the following `NOP` need not execute. Follow the link at `0x1002040` to see the next listed function.

The leftover code pass skips procedure linkage tables such as `.plt`. Other passes can still find functions there. The preview counts direct references to the first byte and shows up to eight sites. Select a linked site to open its instruction. Sites outside the export appear as plain addresses. When the lookup reaches its work limit, the report leaves the count unknown.

The preview shows whether analysis marked the first byte as code and whether the bytes match a known function start pattern. In this example neither check finds evidence of a function. Data can also decode as instructions. Opening the preview leaves the analysis unchanged.

Expand **Leftover code decisions** to see [recorded trials](../analysis/README.md#review-function-entry-decisions) across the entire project. In this sample, the pass rejected `0x1001b60` because that code belongs to another function. An entry can lie outside every gap. When a trial starts exactly at a gap, its preview also shows the decision. Addresses link to instructions included in the export. If the list is partial, its counts describe only the decisions shown.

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

The [implementation order](../roadmap.md) starts with tasks that work on the samples. The offline viewer now shares field definitions between column filters, sorting, copying and CSV export. One command list drives the palette and shortcuts. The Blood library supplies byte formats and links to the addresses behind them.

The next step for a live project is to make the same table operations available to other clients and keep selections stable as results change. An editable desktop also needs progress and cancellation, a message log, linked byte and code views, saved layouts and configurable shortcuts.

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
