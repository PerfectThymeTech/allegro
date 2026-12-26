# Decisions — #165

Baseline: `b6d49b2`; [clarify decisions](spec.md#clarifications).

| Decision | Evidence and trade-off |
| --- | --- |
| Compute the state in one pure function and compare it with `CapabilityPolicy.authorize` in a test. | [The policy](../../code/management/management_app/services/capability_policy.py) decides on one call with real inputs, a published revision and an enabled agent, and gives no reason. Calling it for a row would need invented inputs and still not say which state applies. The function uses the same catalog and schema checks, and the test fails when the two disagree. |
| Read the permission record through a new endpoint for one agent. | Nothing exposes the record today: it can only be changed through `PUT /v1/security/revocations`. The browser needs identifiers only, so the answer leaves out who changed the record and other agents. |
| Show "State unknown" for every row when the record can't be read. | Blocked comes first, so no other state is certain without the record. |
| Check that constraints are a valid schema when they are applied. | Today the editor and publishing accept any JSON object, but every call with an invalid schema is refused. The check is the existing [`invalid_schema`](../../code/management/management_app/services/configuration_validation.py). It also applies on today's page, because both use the same method, and refuses only values that can never work. |
| Turn on a tool that is added to an agent and wasn't configured yet. | Decided in Q3. `add_tool` keeps adding tools turned off, in the dialog and on today's page. |
| Keep a tool with several actions pending until an action is chosen. | The draft has no place for a tool without actions: `set_action` removes an assignment that has none. |
| Remove through a small new method instead of turning off all actions. | `set_action` refuses a tool or action that left the reviewed catalog, and an editor must be able to remove exactly those. |
| Let rows survive a tool that left the reviewed catalog. | `tool_rows`, `connection_rows` and `assignment_rows` look up the reviewed entry and raise an error when it is gone, which breaks the page today. They fall back to the configured name and no actions. |
| Compare with the loaded revision for the warning about published tools. | It is the comparison that #150 uses. With personal drafts the loaded draft can be newer than the published one, so the sentence can appear once too often, which does no harm. |
| Say the warning once in the dialog, above the lists. | Publishing blocks a tool or connection that is turned off or was removed. Today's section moves unchanged, so the sentence stands above it and not in each row. |
| Show today's `tools()` in the dialog, only while it is open. | The answers ask to move the section as it is, not to build it again. |
