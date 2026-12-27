# Decisions — #146

## When to send

- **Decision**: In the background, right after the publish was written.
- **Rationale**: The publish can't fail or wait because of a notification.
- **Alternatives considered**: Waiting up to two seconds as the audit record does delays each publish when the store is slow. A background task of the answer also delays it, because the pages call the API in the same process. An outbox in the publish write would never lose an event, but changes the publish itself.

## Who is told

- **Decision**: One event that names its roles. The reader filters by the current roles.
- **Rationale**: A lost role hides the event at once in the next answer, and the console needs no list of people.
- **Alternatives considered**: One event per role would show a publish twice to a person with both roles.

## Reading state

- **Decision**: One record per person with the read events, changed only if its ETag still matches, with up to five tries.
- **Rationale**: Two tabs can't overwrite each other. The request names the rows on the screen, so an event that arrived later stays unread.
- **Alternatives considered**: "Everything until now is read" marks unseen events. One record per person and event grows for no benefit.

## Expiry

- **Decision**: The container expires records after 30 days, and the reader also leaves out older events.
- **Rationale**: An event is never changed, so its age is right. A reading record expires 30 days after its last change, when every event in it is gone too.
- **Alternatives considered**: A clean-up job adds a moving part.

## How the page asks

- **Decision**: The page state asks the new requests through the existing in-process client, like Releases. A small timer in the browser says when.
- **Rationale**: Session, origin and CSRF checks stay in one place, and rows use the existing components.
- **Alternatives considered**: Asking directly from the browser needs a second way to draw rows. A push over the page's connection needs a list of open pages in every instance.

## Switch

- **Decision**: One Terraform value for container, access and setting. The setting takes only `enabled`.
- **Rationale**: One value can't leave a console without a container.
- **Alternatives considered**: Only the setting, as for the evaluation storage, leaves access and container to later work.

## Which publishes

- **Decision**: Every publish request, also with an access token, and every draft.
- **Rationale**: P146-C1 Q2 says every publish by a signed-in person. `security.py` accepts an access token only with the delegated scope, so it stands for a person. Its name isn't read, so the detail says "a colleague".
- **Alternatives considered**: Leaving out access tokens would miss publishes by people. Reading the name from the token changes the sign-in code for a rare case.
