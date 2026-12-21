# Why validate in the legend?

**Decision:** Compare the two validated names in `legend` before constructing
its list. In [charts.py](../../code/management/management_app/components/charts.py),
`_label` rejects blank names but returns the original text. `stacked_area`
calls `legend` before constructing the plot and `_data_table`.

**Alternatives:** Checking only `stacked_area` leaves direct legend callers
unprotected. Changing `_label` would affect unrelated charts and cannot
compare a pair. Renaming duplicates would guess their meaning, contrary to #288.
