# Recording media exchange v1

This is the recording capability's versioned producer/consumer contract,
not a browser format. The voice backend writes; management reads and deletes.
Use small deterministic cross-app fixtures including an interrupted write.

## Time and bounds

- At successful `ready` send take monotonic zero and UTC start together.
  Timestamp each accepted caller frame (including credited input during a
  goodbye) and each successfully sent assistant frame, excluding the 9-byte
  header. Reject stale input before the tap. Output is independent of play
  acknowledgements. No transcript, model queue or browser clock is involved.
- Keep observed offsets as integer samples `floor(elapsed_ns × 24000 / 10^9)`.
  For rendering each direction, place a frame at the later of its observed
  offset and the previous frame's end. Preserve order on bursts; never mix
  frames of one direction with themselves. Zero-fill gaps, never compact
  muted time. Keep observed and rendered positions distinct for #155; an
  event at `m` ms (#118, #125) addresses sample `24m`. Do not reset on handoff.
- Window by rendered samples, 120,000 per full window. Split crossing frames;
  finalize settled windows in order, including silence. End at the later of
  elapsed time and the last placed sample, limited to 14,400,000 samples.
  Stop **recording only** at 600 s, on reaching 28 MiB compressed per track,
  or on overload. Never append a window exceeding either cap. Mark incomplete
  at a bound, including exact equality. No frames at all means no object.
- Per session: nonblocking FIFO offers, at most 512 frames and 256 KiB of
  queued PCM, at most two working windows ahead per direction. Bound timing
  entries to 4,096 per track/window. Overflow seals the captured prefix;
  do not silently drop frames then claim a complete recording.

## Object format

Create a private append blob once with `If-None-Match: *` and immutable
`v1` metadata from [Recording](../data-model.md) (bounded ASCII values,
≤4 KiB total). Each append uses the next expected byte position. No blind
retry of create or append, no overwrite. Partial appends are not visible.

Each data append contains, in order:

1. A 4-byte unsigned little-endian header length and UTF-8 JSON header
   (≤256 KiB): `version=1`, zero-based `window`, `samples`, and `caller` and
   `assistant` descriptors. Each descriptor has `bytes` (compressed), `frames`
   (ordered triples of absolute observed sample, rendered offset in this
   window, sample count), and `peaks`. Each peak is the maximum absolute PCM
   amplitude (0–32768) of 480 successive samples, including a final short bin.
2. Caller then assistant zlib streams, each independently decodable to exactly
   `2 × samples` bytes (≤240,000), ≤256 KiB compressed each. Reject trailing
   data, excess expansion, invalid counts, overlaps and inconsistent offsets.
3. A bounded JSON index followed by its unsigned 4-byte little-endian length
   and ASCII `REC1`. Index ≤8 KiB: `state` (`open`, `complete`, `incomplete`,
   `failed`), cumulative `samples`, `callerBytes`, `assistantBytes`, and
   `windows` (at most 120 ordered `[startByte,endByteExclusive]` pairs
   covering header-length through assistant stream, excluding index).
   An index-only append can finalize an already flushed prefix.

The writer can commit both tracks, peaks and index in one append (<1 MiB).
Read at most the last 8,200 bytes for the latest index, then only needed
windows under the same ETag. Validate all lengths against object size before
allocation. Treat unknown versions, invalid metadata or corrupt indices as
unavailable, never arbitrary ranges or silent success. No automatic deletion
of an otherwise usable prefix after worker failure. New writers must not
emit a new format until readers support it; retain v1 reads through expiry.
