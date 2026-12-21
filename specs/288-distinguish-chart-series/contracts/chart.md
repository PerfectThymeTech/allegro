# Stacked chart naming contract

`legend` takes two ordered `(name, tone)` entries. `stacked_area` derives
these from the [series pair](../data-model.md). Both reject a duplicate pair
with `ValueError` before rendering. As for blanks, never include supplied
values in the error or substitute a label.

For valid input the same names identify the solid and dashed keys and the
corresponding columns in **Show data**. All other [chart requirements](../../../docs/management-frontend.md#charts)
remain unchanged, including how to select a tied maximum.
