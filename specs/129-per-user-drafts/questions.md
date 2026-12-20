---
feature: 129-per-user-drafts
gate: clarify
round: 1
status: superseded
---

# Superseded questions: original clarify round 1

The [requested rewrite](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896798017)
against the revised #129 superseded all five questions below. None was answered.

Reply on [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290) with one
comment starting with `@copilot`. Use a letter for each answer, `yes` for its
recommendation, or your own short answer (up to five words). You can also answer
in a live session. These numbers refer to this round, not the parent issue.

## Q1: Read access before Releases

**Question:** Who may read another editor's draft and audit before the approver role ships? (FR-003)

Why it matters: #129 both denies non-editors access and allows approvers to read sensitive drafts, but #166 introduces that role.

**Recommended:** Option A - Allow other editors to read now and add read-only approver access with #166. This preserves today's role boundary.

| Option | Description |
| --- | --- |
| A | Editors only for now. Approver-only accounts gain read access with #166. |
| B | Bring the approver role into #129 for read-only access, leaving approval itself in #166. |

Only the owning editor may change or publish. Tester-only accounts never get access.

## Q2: Draft lifetime and loss of access

**Question:** How long should saved drafts survive inactivity or loss of the editor role? (FR-002)

Why it matters: Silent deletion loses work, but indefinite retention keeps unpublished prompts and settings.

**Recommended:** Option A - Keep drafts until publish or discard and revoke the former editor's access immediately. Restoring the role restores their work.

| Option | Description |
| --- | --- |
| A | No inactivity expiry. Retain the draft on role loss without granting the former editor access. |
| B | Expire drafts after 90 days without an edit, including while the owner lacks access. |
| C | No inactivity expiry, but delete the draft on confirmed removal of the editor role. |

All options deny access immediately on role loss and keep metadata audit retention separate.

## Q3: Draft status at a glance

**Question:** How should the top bar and Releases sidebar show the provisional revision, change count and review action when a draft has changes or is empty? (FR-008–010)

Why it matters: Multiple editors can see the same next number, and narrow screens leave little room for the count.

**Recommended:** Option A - Use the #129 layout: “Draft R14 · 4 changes” then “Review and publish” after search, an R14 Releases badge, and nothing when empty.

| Option | Description |
| --- | --- |
| A | Use the proposed layout. Hide the badge on the ≤1180 px rail; below 768 px show “Draft R14” and the named rocket icon. |
| B | Same layout and empty state, but label the pill “Draft (next: R14) · 4 changes” to emphasize provisional numbering. |
| C | Use A for changes, but keep a “No changes” indicator after search when empty, without a button or badge. |

In all layouts the warning dot has an accessible update message, and non-editors see no draft controls.

## Q4: Change categories

**Question:** Which categories should describe community, tool and global voice edits alongside Agent, Handover and Channel? (FR-006)

Why it matters: The categories determine how editors recognize targets in comparisons and choose what to discard.

**Recommended:** Option A - Add Community and Tool, and keep voice platform rules and the global voice prompt under Channel. This distinguishes shared settings from individual agent instructions.

| Option | Description |
| --- | --- |
| A | Five kinds: Agent, Handover, Channel, Community and Tool. Shared voice instructions are Channel changes. |
| B | Use those five plus a Platform kind for shared voice instructions and rules. |
| C | Use only the original three: group community and tool edits under Agent and shared voice edits under Channel. |

## Q5: Audit frequency

**Question:** If an editor saves the same field twice and then restores its base value, how many audit entries should remain? (FR-018)

Why it matters: The outstanding change disappears, but auditors may need to distinguish all three accepted edits.

**Recommended:** Option A - Keep three metadata-only entries, one for each save. This preserves attribution without storing the values.

| Option | Description |
| --- | --- |
| A | Record each accepted edit, including a return to base, independently of the change count. |
| B | Combine edits to the same target within one session into one metadata entry. |

Discard, update and publication each remain separate actions. Neither option stores prompts, values or differences in the audit.
