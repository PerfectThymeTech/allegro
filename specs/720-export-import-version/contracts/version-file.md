# Contract: the exported version and its two actions — #720

Compatibility: additive. The routes are new, and the new fields of a draft and a version are left out when there is no origin. A console from before this feature can't read a draft or version that has one (see *Recovery* in the [plan](../plan.md#impact-rollout-and-recovery)). Files of format 1 stay readable for later consoles; a console refuses a newer format.

The first part becomes `docs/version-file.md`, which #721 uses.

## The file

One JSON file in UTF-8 with an indentation of two spaces, a line feed at the end and a
fixed order. The console names it, for example, `allegro-int-r28.json`. The same version
always gives the same bytes.

```json
{
  "formatVersion": 1,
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
      ]
    }
  },
  "environmentValues": {
    "tools": {
      "opening-hours": {
        "approvedDestinationRef": "hours-int"
      }
    },
    "mcpConnections": {}
  },
  "checksum": "4a9ace8bc8d6361924550a00ca69b8a495e877a434128a30ced0df2920b67fa8"
}
```

| Field | Meaning |
| --- | --- |
| `formatVersion` | Version of this format. It rises when a field is added, removed or changes its meaning |
| `environment`, `revisionNumber` | Where the version was published, and its number there |
| `releaseNote` | Its note, left out if there is none |
| `configuration` | The complete content, the same in every environment |
| `environmentValues` | Names of the approved address and sign-in of each tool and MCP server in that environment, never the address or secret itself: `approvedDestinationRef` of a tool, `approvedEndpointRef` and `credentialRef` of a server. An import only compares them and uses its own |
| `checksum` | Finds damage and changes by hand. It doesn't prove who made the file |

Not in the file: callers, datasets, judges, recordings, conversations, settings of Azure,
names of models, who made or published the version, and when.

### Texts

These texts are lists of lines, so that Git shows only the changed ones. Join them with a
line feed: `releaseNote`; of an agent `prompt`, `voiceAddition`, `textAddition` and
`description`; of a community `routingDescription`; of `conversationSettings`
`voiceInstructions`, `voicePlatformRules`, `voiceGlobalPrompt`, `textPlatformRules` and
`textGlobalPrompt`.

### Check the checksum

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

### Compare two files

No output means the same content, also if the files come from different environments.

```sh
jq -S .configuration allegro-int-r28.json > int.json
jq -S .configuration allegro-tst-r3.json > tst.json
diff int.json tst.json
```

## `GET /draft/v1/export?revision=revision-…`

| Status | Meaning |
| --- | --- |
| 200 | `{"name": "allegro-int-r28.json", "file": "…"}`, recorded in the audit |
| 401, 403 | Not signed in or not an editor at that moment |
| 413 | The file would be larger than 2 MB |
| 422 | Unknown version, or the secret check found something; the answer never has the text |
| 503, 504 | Store or audit not available; there is no file |

## `PUT /draft/v1/import`

Check: `{"file": "…"}` stores nothing and answers 200:

```json
{"environment": "INT", "revisionNumber": 28, "note": "…", "changedByHand": false,
  "changes": [], "missing": ["…"], "environmentValues": ["…"], "blockers": ["…"],
  "draft": true, "version": "…", "operation": "…", "liveEtag": "…"}
```

`changes` has the form of a draft's changes. The lists of texts are sentences. With
`blockers` or without `changes`, the page offers no **Use as my draft**.

Confirm: the same `file` with `version`, `operation` and `liveEtag` from the check and
`replace`, which says whether the editor agreed to replace a draft. 200 answers like
every draft command.

| Status | Meaning |
| --- | --- |
| 401, 403 | Not signed in or not an editor at that moment |
| 409 | Live or the draft changed, or `replace` doesn't fit; nothing stored, check again |
| 413 | Above 2 MB |
| 422 | `file_damaged`, `file_newer`, or the issues of a publish |
| 503, 504 or no answer | Unknown after a confirm; the page reads the draft and doesn't send again |

Both are `no-store`. Session, origin and role checks are those of
[#129](../../129-per-user-drafts/contracts/drafts.md).

| Case | Sentence on the page |
| --- | --- |
| Damaged | This file is damaged or isn't an exported version. |
| Too large | This file is larger than 2 MB. |
| Newer format | This file comes from a newer console. Update this environment first. |
| Changed by hand | This file was changed after the export. Check the changes before you go on. |
| Same as live | Nothing would change. The content is the same as live. |
