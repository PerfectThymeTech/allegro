# Data model: Five calls can store their changes at the same moment

No stored field, format or allowed value changes. The shared record is still
written only by a call that has read its newest version. Only the number of
tries changes:

| Change | Loop in `admission.py` | Writes | Tries before | Tries now | After the last try |
| --- | --- | --- | --- | --- | --- |
| Take a slot | `reserve` | 1 | 4 | 10 | `authority_conflict`, as today |
| Change a slot, for example settle a request | `_change` | 1 | 4 | 10 | `authority_conflict`, as today |
| Block a slot for cleanup | `fence_for_cleanup` | 1 | 4 | 10 | `authority_conflict`, as today |
| Free a slot | `release` | 2 | 4 | 10 | The slot stays taken, as today |
| Owner heartbeat | `heartbeat` | 1 | 4 | 10 | `authority_conflict`, as today |
