# MathFixer 2.4.0

## Start with version 2.4

Extract the full Windows ZIP. Keep the _internal directory beside MathFixer.exe. The optional embedded Python package uses runtime instead. Search the review list by formula, context, position or format. Use Keep original to exclude an item, then regenerate from the original file. Approve identical visible rows selects only matching proposals with the same risk. High-risk rows require individual review. For a Python installation, install the GUI extra and Pandoc as described below.

1. Add examples/academic-fa.docx and choose **Scan only**. Scanning writes no output.
2. Double-click a row to inspect the location, context, reason and locally typeset preview. Edit the expression in the lower editor. Fonts and spacing can differ in Office Math.
3. Check the desired Word or TEX changes, save, then **Apply selected changes**. Selection is per document. Unreviewed documents in the queue use automatic items only. The academic example has seven automatic items and two that require approval.
4. **Scan & repair files** is the direct route. Inferred equations and ambiguous repairs stay unchanged without approval. **Cancel processing** stops queued work and interrupts local converters. Already published files remain. A pending provider request may take until its timeout to return.
5. Under **Advanced tools** choose project mode, JSON template rules, PDF comparison, Word export or opt-in AI diagnostics. Project copying is off at startup. Add only the main file and choose a separate empty destination outside the source project.
6. In single-file mode, included chapters receive diagnostics but are left unchanged. Try project mode on examples/paper/main.tex. PDF generation for this example requires XeLaTeX.

**Validation scope.** Review scientific meaning and final typography. The engine checks package preservation and surrounding text. The TEX scanner recognizes common math environments and leaves unsupported constructs for manual review.
