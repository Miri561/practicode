FIX_KEYBOARD_LAYOUT = """\
Fix text that was typed with the wrong keyboard layout (Hebrew vs English) in: {path}

Workflow
1. Call scan_file(path). Read `summary`/`by_classification`, then every page (`has_more`).
2. Decide each suspect yourself from its `context`, `previous_segment`/`next_segment` and `evidence`:
   - both_valid: a real word in both readings (e.g. "עם" vs "go"). About 5% of common words are
     like this, and neighbours of the same language as the original usually mean it is correct as
     is. Judge by the MEANING of the
     whole sentence, not only the language of neighbouring words: a single English word inside
     a Hebrew sentence is normal. If you cannot tell, ASK the user.
   - conversion_likely: the original is not a word and the conversion is. Usually fix it.
   - unknown_both: may be a person/place name or jargon. Never "fix" a name. If unsure, ask.
     When the user confirms a name, call remember_term so it is skipped next time.
   - hebrew_in_code: Hebrew letters in code are suspicious, but Hebrew UI strings are legitimate.
3. `original` and each candidate `text` include any surrounding punctuation/quotes exactly
   as they must be written: keep them in your replacement so code and sentences stay intact.
   Choose the final replacement text yourself, including upper/lower case (SMALL vs small) and
   which candidate variant (punctuation handling). Use convert_text for partial conversions.
4. Collect all open questions into ONE message to the user; do not guess.
5. Call apply_corrections with dry_run=true, show the user a short summary of the changes,
   and only then call it with dry_run=false (pass file_hash from the scan).
6. Tell the user to reload the document if it is open. Offer undo_last_fix.
"""
