# Research: Console v2 Channels voice samples

## Where the clips live and how they are served

- **Decision**: WAV files named after the voice ID in a folder inside the `management_app` package, served by one route behind the editor role.
- **Rationale**: The container image already contains the whole package, so the clips ship with it. `require_manager` already gives the session and role check.
- **Alternatives**: The frontend's `assets` folder is served without a role check. Blob storage needs infrastructure the issue rules out.

## How a voice is matched to a file

- **Decision**: List the folder and look the requested ID up in that list.
- **Rationale**: The request text never becomes a path, and the same list tells the page which voices have a sample.
- **Alternatives**: Building the path from the ID needs its own checks against path tricks. A separate list file can go stale.

## Clip format

- **Decision**: WAV, 24 kHz mono 16-bit, exactly what the voice connection returns.
- **Rationale**: Python writes it without a dependency and browsers play it. A full 8-second clip is 384 KB, so 22 clips are at most 8.4 MB.
- **Alternatives**: MP3 or Opus are smaller but need an encoder.

## Playing in the browser

- **Decision**: One small browser component per card that shares a single "now playing" reference. It owns the button and the "Sample unavailable" text.
- **Rationale**: Stopping the previous sample and stopping on leaving work without a round trip to the server, even when the network is down.
- **Alternatives**: Keeping the playing voice in the server state is slower and can't show a failure while offline. The browser's own audio controls add seek and volume, which nobody asked for.

## Separating play from choosing

- **Decision**: The button is a sibling of the voice's label. An invisible layer of the label covers the rest of the card, below the button.
- **Rationale**: No control sits inside another one, and the whole card still chooses the voice.
- **Alternatives**: A button inside the label is a nested control. A click handler on the card would need its own keyboard support.

## Creating the clips

- **Decision**: The script uses the runtime's `CATALOG`, `GptLiveProtocol` and `sdk_socket`, with its own fixed instruction and one session per voice. It cuts silence at both ends, checks the 8-second limit, then replaces the file in one step.
- **Rationale**: Allegro's only voice model is `gpt-live-1`, and reusing the protocol keeps its message checks. A clip that fails never touches the earlier file.
- **Alternatives**: `GptLiveAdapter` needs a running conversation slot. A text-to-speech model would be a second deployment, and its voices could sound different.

## Where the script is tested

- **Decision**: In the backend test suite, with a stand-in for the connection.
- **Rationale**: The script needs the runtime's packages, which the tools environment doesn't have.
- **Alternatives**: Copying the message shapes into the script would make it testable there, but they could drift from the runtime.
