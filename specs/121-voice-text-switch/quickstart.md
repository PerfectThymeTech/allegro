# Quickstart: Verify the switch

`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`. Run `<ci> prepare`
once, then `<ci> check` after each task.

## Automated

| What is proven | Where |
| --- | --- |
| The store confirms, loses its answer, refuses, or gives no clear answer | backend, `tests/integration/test_channel_switch.py` |
| Something new during saving is saved too, and 4 seconds are the limit | the same file |
| A second press has its own id and everything that was said in between | the same file |
| The call ends by itself, with **End** or by leaving the page during saving: no id, and no text starts | the same file, and management, `tests/browser/test_lab_switch.py` |
| A switch during an answer, during a tool, twice, and after **End** | the same file |
| Another person, another version and a changed draft can't go on | the same file |
| The first text message fails and is sent again: one text entry with both tries | the same file |
| A call without a switch stores nothing and sends the same messages as before | the same file, and the existing voice tests without a change |
| Ticket, both control lists, refusal for applications | management, `tests/contract/test_channel_switch.py` |
| Button, notice, thread, focus, failed switch, text that can't start, 320 px | management, `tests/browser/test_lab_switch.py` |
| The entries name each other; old entries look the same; a link without a target says so | the record and timeline tests |
| The log event has no words | the telemetry test of the runtime |

## By hand in `int`

1. Talk to an agent after a handover, and say an order number. Choose **Switch to text** and ask
   "Which number did I give you?". The same agent answers with the number, without a greeting.
2. Switch while the agent is speaking. Typing is possible within 2 seconds (9 of 10 tries).
3. Open **Conversations**. The entry of the call leads to the text and back.
4. Make a call without a switch. Its entry looks as before, and the text history has no new document.
