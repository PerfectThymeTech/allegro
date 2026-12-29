# Research: Console v2 · Judges: turn-taking check

| Question | Decision | Why | Not chosen |
| --- | --- | --- | --- |
| Are the stored start and stop of a part enough? | No. Keep the stretches in one optional field (Q1) | A part joins pauses up to its end, so an overlap or a late stop inside it can't be seen | Two new fields, a record of its own, a recording |
| Where is the rule decided? | In the management app | All times are there. The runtime would need a new request | The judge endpoint of the runtime |
| How is a limit stored? | Whole milliseconds, a multiple of 100 | Whole numbers keep their exact form in storage | Decimal seconds |
| How is it typed? | Text field in seconds | The stepper and slider take whole numbers only | A new control |
| Which pause splits a stretch? | 0.3 seconds, as in the spec | Shorter gaps occur between words | The end of a part, which is longer |
| Is the slowest answer stored? | No, calculated when shown | It follows from the times, also after a rule was corrected | One more field of a result |
| How are values compared? | Rounded to a tenth of a second | The sentence can't contradict the limit | Exact values, which would show "2.0 is over 2.0" |
| What if one part of a call has no times? | The whole call is "Not applicable" | Half a call could pass wrongly | Judging the rest |

The first four words are compared without capital letters and punctuation (Q3). A model isn't used: the
issue asks for fixed rules, and the same call must always get the same result.
