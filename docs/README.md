# The feature index

This folder lists what Gutted has to do to match Ghidra 12.2 and IDA Pro 9.5. The [scoreboard](features.md) counts the features and shows how many of them Gutted has.

The [implementation order](roadmap.md) explains which tasks come first and how to check each one.

## One folder for each area

Every folder holds the same three files:

- `README.md` explains the area. It says what the area is for, how Ghidra and IDA Pro approach it, and what that means for Gutted.
- `features.tsv` lists the features, one on each row. GitHub shows it as a table that you can search.
- `sources.tsv` lists the evidence. It connects each feature to the parts of Ghidra and IDA Pro that show it.

## What a row means

A row is one capability that a person could ask for, test, and tick off by itself. When both tools have the capability under different names, it is still one row.

| Column | Meaning |
|---|---|
| `id` | The area and a short name, such as `graphs.call-tree`. An id does not change once the code refers to it. |
| `feature` | A plain name for the capability. |
| `summary` | What a person can do with it, or what the engine works out. |
| `ghidra`, `ida` | What each tool calls it, or `-` when the tool does not have it. |
| `layer` | The lowest part of Gutted that has to implement it: `core`, `cli`, `ui` or `service`. |
| `status` | `planned`, `partial` or `done`. A feature is done when it works and a test proves it. |

## Where the list comes from

[`inventory.tsv`](inventory.tsv) names the things that the two tools ship. For Ghidra, these are the plugins, analyzers, loaders, exporters, file systems, scripts, processors, extensions and help topics of a released copy. For IDA Pro, they are the pages and the action reference of the public documentation. A feature cites each of them, or the inventory says why it is not a feature.

AI agents wrote the rows from these sources, and other agents tried to prove them wrong. At the end, a model that had not worked on the index checked 200 random rows. It found 190 right and 7 wrong, and could not settle 3. Those ten are fixed, but expect a mistake in about one row out of thirty.

The method has another limit. Nobody ran IDA Pro for this, so a feature that its documentation leaves out is missing here. If you find a mistake or a gap, please fix the row.

## Change the index

1. Edit the tables. Cells are separated by tabs.
2. Update the scoreboard, which also checks every table:

   ```sh
   blood run gutted.tools.index.main -- --write
   ```

3. Commit the tables and `features.md` together. CI runs the same check.
