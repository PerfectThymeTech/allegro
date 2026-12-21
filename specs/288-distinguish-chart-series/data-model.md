# Ordered series pair

- `Series.name`: nonblank. Compare the two names after removing leading and
  trailing whitespace, without changing case or internal spacing. Keep the
  originals for display.
- `Series.tone`: an existing chart tone, not part of name comparison.
- `Series.counts`: one nonnegative integer per time. The first series forms
  the lower boundary; the sum forms the upper boundary. No stored data changes.
