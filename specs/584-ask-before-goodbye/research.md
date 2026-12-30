# Decisions

| Topic | Decision | Why | Rejected |
| --- | --- | --- | --- |
| Signal for a requested moment | A short list of phrases in Allegro's own words | The maintainer's answer to Q1. It needs no model call, and a missed phrase does no harm | The caller's words as well, or no signal |
| Form of the phrases | Short word groups, whole words only | Allegro words it differently each time ("No rush", "I'm here when you've got it") | Whole sentences, or patterns that are hard to read |
| Which words are searched | All of Allegro's words since the caller last spoke | The phrase often comes with other sentences, and the words arrive in small pieces | Each piece alone: a phrase can be cut in two |
| When to search | Only when the idle limit is reached | Once per silence is enough | At each piece of text |
| Late words of the caller | They clear Allegro's words only if they ended after Allegro began to speak | The text of "One moment" can arrive after "Take your time" | Clearing always: the requested moment would be lost |
| Speaking the question | A fixed instruction, sent like a remark | The voice model says it in the caller's language, as it does with remarks | A finished sentence per language, or the Goodbye agent, which needs a model call |
| Second idle limit | Starts when the question is sent, and again when it has been spoken | The call ends even if the question is never spoken | Only after it was spoken: a silent voice model would keep the call open |
| The 60 seconds | A constant, counted from the moment at which both sides are quiet | The issue gives the number, and nobody asked for a setting | A setting |
| Keeping the call open for 60 seconds | Renew the idle limit whenever it is about to pass | The existing renewal does it, and the stored limit stays correct for all other checks | A longer idle limit for one call |
| Phrases in the question itself | They don't matter after the question | "No rush, are you still there?" must not delay the goodbye | Searching them too |
| Reason for the end | Stays `inactivity` | Records and statistics go on as before | A new reason |

## What the runtime can't know

- Whether the voice model says the question at all, and in which words. The tests cover
  that it is sent. Only the check in `int` shows what is heard.
- Words that the caller is saying just when the idle limit is reached. They arrive up to
  three seconds late, so the question can still come. The caller's words then count as an
  answer.
- Which other ways the voice model finds to agree. The calls in `int` show whether the list
  needs more phrases.
- Whether a short "Thanks" ends the requested moment. It counts as speaking, so the normal
  idle limit applies after it, unless Allegro says a listed phrase again.
