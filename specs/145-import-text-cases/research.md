# Decisions: Console v2 · Datasets: import text cases

## Send the file in pieces over the page's connection

- **Decision**: The browser cuts the file into pieces of at most 240,000 bytes and sends each
  as a base64 event of the page. The server puts them together in memory.
- **Rationale**: Every event already passes the session and owner checks, and the connection
  the origin check (`reflex_security.py`). Base64 keeps the raw bytes, so the server decides
  whether they are UTF-8. The connection hands over the events of one page one after
  the other, and Reflex runs them in that order.
- **Alternatives considered**:
  - Reflex's upload: its `/_upload` route is blocked on purpose, and a test says so. Opening it
    would need its own session, role and origin checks before it reads anything.
  - One message: engine.io refuses one above 1,000,000 characters (`max_http_buffer_size`),
    and 1 MB is 1.33 million in base64. Raising the limit would affect every user and event.
  - Reading the file as text in the browser: it replaces broken characters silently, and the
    text can still be too long for one message.
  - A new endpoint: excluded by the issue.

## Refuse events that Reflex would log

- **Decision**: The guard refuses an event if its name isn't in Reflex's registry, or if its
  arguments don't fit the handler. It uses Reflex's own conversion and type comparison for that.
  It logs a fixed code.
- **Rationale**: Reflex logs both kinds of event with their values. Tried with a throwaway copy
  of the app: all 189 registered events pass with fitting values, and changed names, extra
  arguments and JSON values of every other type are refused without a trace of the text. The
  conversion alone isn't enough: it lets a list pass as text, and Reflex logs such a value when a
  handler stores it. A page from before an update connects and is told to
  reload. The 88 browser tests of the frame, the Test Lab and the Datasets page pass, and a page
  whose connection drops reconnects. In this browser run the guard checked 1,476 events of 28
  kinds and refused none.
- **Limits**: Conversion and comparison are private functions of Reflex. The version is pinned,
  and the test over all events fails if an update changes them. Reports of browser errors
  have their own message, which Reflex shortens and limits. They hold error messages, not
  pieces of the file.
- **Alternatives considered**: A list of allowed events needs care with every new one. A filter
  on Reflex's loggers depends on its wording. A check only in the import comes too late.

## Check with the service that saves

- **Decision**: `EvaluationService.check()` runs the part of `save()` that needs no stored
  data. It gets the dataset and the expected version, because `save()` measures the whole
  stored version, which is a few hundred bytes larger than its cases. The import calls it once per line and then for the whole new version.
- **Rationale**: Format, limits, secrets and size have one implementation, so a checked import
  can only fail on something that changed since.
- **Alternatives considered**: Calling `parse` from the module would skip secrets and size. A
  dry run of `save()` would mix reading and writing.

## Strict reading of each line

- **Decision**: Split at line feeds only. Refuse repeated fields, `NaN` and `Infinity`. Treat
  every reading error as a problem of that line.
- **Rationale**: Tried with Python 3.15: `json.loads` keeps the last of two equal fields and
  accepts `NaN`. A number with thousands of digits raises `ValueError`. Lists nested 100,000
  deep load, and the model then refuses them. `str.splitlines` also splits at characters that
  are valid inside JSON text, which would shift the line numbers.
- **Alternatives considered**: A streaming parser is a new dependency without a benefit at 1 MB.

## Accept a byte order mark

- **Decision**: Ignore a UTF-8 byte order mark at the start of the file.
- **Rationale**: Some Windows editors add it, and the first line would otherwise be a puzzling
  problem. The file is still UTF-8.
- **Alternatives considered**: Refusing it helps nobody.

## Reuse the page's save

- **Decision**: Import is one more dialog of the Datasets state, with its own mixin module.
- **Rationale**: Conflict, unclear save, lost role and the result message already work there.
- **Alternatives considered**: A separate state would copy all of it. More code in
  `state/datasets.py` conflicts with #318.
