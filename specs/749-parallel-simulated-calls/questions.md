---
feature: 749-parallel-simulated-calls
gate: converge
round: 1
status: answered
---

# Open question: the check of the technical identities

## Q12: Refuse the technical identities for conversations of people

**Question:** The separate check that you asked for with Q11 found one gap of low severity: the runtime itself doesn't stop the two technical identities of simulated callers from opening a voice or text conversation of a person. What should I do with it?

**Recommended:** B, fix it now. It takes a few lines in the runtime and a test, and stays below your limit of 320 lines. Then FR-009 and your condition hold in the runtime itself.

- **A. Fix highest severity issues.** There is only one finding, so this is the same as B.
- **B. Fix all issues.** The runtime refuses both names on the addresses for conversations of people.
- **C. Commit a summary of findings.** I write the finding into `SECURITY-REVIEW.md` and change no code.
  FR-009 then has to change, because it says that none of these identities may reach a conversation of
  a person. A changed spec needs your approval again.

What is right today: the second identity may do exactly what the first one may, and the management app
only ever issues permits for them that hold the hash of a simulated caller. A permit with this hash is
refused for the voice conversation of a person. What is missing: a permit for one of these names
**without** the hash would be accepted in `code/backend/src/caller_runtime/api/voice.py` and `text.py`.
Nobody can make such a permit without the signing key and the workload identity of the management app.
The gap is older than this feature and also holds for the first identity.

Why it matters: converge can't finish while FR-009 isn't fully met.

**Answer:** B (@marvinbuss, 2027-01-02). The runtime refuses both identities for the voice and text
conversations of people, with one check for both places if possible. The limit of 320 new lines of
product code stays.

The answers of the earlier rounds are in the specification, the research and the ledger.
