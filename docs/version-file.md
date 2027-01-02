# File of an exported version

An editor can export a published version on **Releases** in the
[v2 console](configuration-guide.md#view-and-compare-revisions-console-v2). The file is made
to be kept in Git and to be read, checked and compared without the console.
[Move a version to another environment](configuration-guide.md#move-a-version-to-another-environment)
shows the way of a file through both consoles.

## The file

One JSON file in UTF-8 with an indentation of two spaces, a line feed at the end and a
fixed order: fields as in the example, and the items of each list directly in
`configuration` sorted by their ID. Lists inside an item keep their order. The console
names it, for example, `allegro-int-r28.json`. The same version always gives the same bytes.
A version whose file would be larger than 2 MB isn't exported.

```json
{
  "formatVersion": 2,
  "environment": "INT",
  "revisionNumber": 28,
  "releaseNote": [
    "Opening hours moved to the first answer."
  ],
  "configuration": {
    "agents": [
      {
        "agentId": "agent-hotline",
        "name": "Hotline",
        "prompt": [
          "You answer questions about opening hours.",
          "Keep it to one sentence."
        ],
        "enabled": true,
        "role": "ordinary",
        "communityId": "community-service",
        "capabilityAssignments": [
          {
            "agentId": "agent-hotline",
            "toolId": "opening-hours",
            "permittedActionNames": [
              "lookup"
            ],
            "allowedInputConstraints": {}
          }
        ],
        "description": [
          "Questions about opening hours."
        ]
      }
    ],
    "communities": [
      {
        "communityId": "community-service",
        "name": "Service",
        "routingDescription": [
          "General questions."
        ],
        "enabled": true,
        "entryAgentId": "agent-hotline",
        "routable": true
      }
    ],
    "relationships": [],
    "communityConnections": [],
    "tools": [
      {
        "toolId": "opening-hours",
        "name": "Opening hours",
        "description": "Looks up opening hours.",
        "schemaVersion": "1.0.0",
        "inputSchema": {
          "type": "object"
        },
        "outputAllowlist": [
          "hours"
        ],
        "enabled": true,
        "mcpConnectionId": null,
        "effect": "read_only",
        "classification": "public"
      }
    ],
    "mcpConnections": [],
    "conversationSettings": {
      "voice": "marin",
      "idleTimeoutSeconds": 60,
      "voiceGlobalPrompt": [
        "Speak calmly."
      ],
      "speakingStyle": "Warm and calm, in short sentences.",
      "pronunciations": [
        {
          "word": "Allegro",
          "sayAs": "a-LEG-roh",
          "language": "German"
        }
      ]
    }
  },
  "environmentValues": {
    "tools": {
      "opening-hours": {
        "address": "4cf2a6a58fbfb62c"
      }
    },
    "mcpConnections": {}
  },
  "checksum": "0aa70ef1bd8b29ae15c283a80955a74659aeae73bfd4dde3183764e0417a980a"
}
```

| Field | Meaning |
| --- | --- |
| `formatVersion` | Version of this format. It rises when a field is added, removed or changes its meaning, except for new fields of an MCP server (see *Later fields of a server*) |
| `environment`, `revisionNumber` | Where the version was published, and its number there |
| `releaseNote` | Its note, left out if there is none |
| `configuration` | The complete content, the same in every environment |
| `environmentValues` | Fingerprints that tell whether an address or sign-in differs, without naming it: `address` of each tool, `address` and `signIn` of each MCP server. Each is the first 16 hexadecimal digits of the SHA-256 of the name of the approved entry in that environment. Somebody who guesses the name can confirm it, so it isn't a secret. An import only compares them and uses its own values. Servers from the console and their tools have none (see *Servers from the console*) |
| `checksum` | Finds damage and changes by hand. It doesn't prove who made the file |

Not in the file: callers, datasets, judges, recordings, conversations, settings of Azure,
names of deployed models, who made or published the version, and when.

## Texts

These texts are lists of lines, so that Git shows only the changed ones. Join them with a
line feed: `releaseNote`; of an agent `prompt`, `voiceAddition`, `textAddition` and
`description`; of a community `routingDescription`; of `conversationSettings`
`voiceInstructions`, `voicePlatformRules`, `voiceGlobalPrompt`, `textPlatformRules` and
`textGlobalPrompt`. A line never has a line feed in it.

## Versions of the format

| `formatVersion` | What is new |
| --- | --- |
| 1 | The first format |
| 2 | `conversationSettings` can have `speakingStyle`, one line of text, and `pronunciations`, a list of entries with `word`, `sayAs` and an optional `language`. The list keeps its order |

The console writes the newest format and reads every earlier one. An earlier console refuses a file
with a newer format and says so.

## Servers from the console

An editor can add a public MCP server by its address. Such an item of `mcpConnections` has `address`, and
each of its tools has `allowed` with the `description` that an editor allowed and, if the server says so,
`readOnly`. The address is public and the same everywhere, so it is part of the content.

The file doesn't say who allowed a tool, and when. The editor who imports the file allows its tools in the
new environment, except those that its live version already has unchanged. An import never contacts a server. If a tool has changed on the server, its calls are
refused until an editor allows it again.

An environment that doesn't allow such servers leaves them out with their tools and names them.

## Later fields of a server

An item of `mcpConnections` can get a new optional field later without a new `formatVersion`: a reader that doesn't know the field leaves this server out and names it. This doesn't count for a new field inside one of its tools: that needs a new `formatVersion`.

## Check the checksum

SHA-256 over the file without `checksum`, as JSON with sorted keys, without spaces, in
UTF-8. The command ends with 0 if it fits. Indentation and line ends don't matter.

```sh
python3 -c '
import hashlib, json, sys
file = json.load(open(sys.argv[1], encoding="utf-8"))
expected = file.pop("checksum")
text = json.dumps(file, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
sys.exit(hashlib.sha256(text.encode()).hexdigest() != expected)
' allegro-int-r28.json
```

## Compare two files

No output means the same content, also if the files come from different environments.

```sh
jq -S .configuration allegro-int-r28.json > int.json
jq -S .configuration allegro-tst-r3.json > tst.json
diff int.json tst.json
```
