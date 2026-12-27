# Data model: Latency of turns

## Stored in the record

One optional field on `RecordSummary`, the part of the record document of #118
that the list and the totals read.

| Field | Type | Rule |
| --- | --- | --- |
| `RecordSummary.latency` | `Latency`, optional | Left out until a turn is counted |
| `Latency.steps` | `1` | Version of the steps. No other value is accepted |
| `Latency.audible` | `Histogram`, optional | Voice: caller stops to first audio |
| `Latency.reply` | `Histogram`, optional | Text: request to completed reply |

At least one of `Latency.audible` and `Latency.reply` is present. A histogram has:

| Field | Type | Rule |
| --- | --- | --- |
| `Histogram.counts` | 38 whole numbers | Each 0 to 999,999,999; at least one above 0 |
| `Histogram.estimated` | whole number | 0 to the sum of `counts` |

The number of timed turns is the sum of `counts`. It isn't stored twice.

## Steps, version 1

A wait belongs to a step when it is at or above its lower limit and below the
next limit. The first step is below 100 ms. The last one is 60,000 ms and more.

```text
100, 119, 143, 170, 204, 243, 290, 347, 414, 495, 591, 706, 843, 1007, 1203,
1437, 1717, 2051, 2449, 2926, 3495, 4174, 4986, 5956, 7114, 8497, 10149, 12123,
14481, 17296, 20660, 24677, 29476, 35208, 42054, 50232, 60000
```

- **Reported value of a step:** the rounded square root of
  `lower limit × (next limit − 1)`; 50 for the first step, 60,000 for the last.
- **Percentile *p* of *n* turns:** the value of the step that holds the turn with
  rank *p* × *n* ÷ 100, rounded up.

## Which turns count

| Turn | Counts |
| --- | --- |
| Completed, start known | Yes |
| Completed, start estimated | Yes, also in `estimated` |
| Interrupted | No |
| Failed or cancelled | No |
| Greeting, goodbye without a request | No (not a turn in #125) |

## Returned values

See the [contract](contracts/turn-latency.md). They are computed when read.
Percentiles are never stored.

## Integrity

Integrity: counts only grow. Each write adds the difference since the last one, the existing duplicate check prevents adding it twice, and an invalid stored value makes the read fail instead of giving a wrong number.

- Totals add up the histograms of all matching records. The whole period is the
  sum of its buckets.
- Expired records are left out as today, and so are their turns.
- If rows of an older text record already use the room for timing, `latency`
  stays absent for that record.
- A count that reaches the maximum stays there. The write doesn't fail.

## Transition

Transition: no migration. Records without `latency` stay valid, keep their exact stored form and count as "no timing".

- A text conversation from before the change gets `latency` with its next
  completed turn. Earlier turns aren't added.
- Going back to an older runtime: see [research R8](research.md#r8-going-back-to-an-older-runtime).
