# Data model: An expired voice session always says that it expired

No stored data, message or setting changes. This is the reason a client gets, by what ended the
voice session first.

| First cause | Who can notice it | Close code and reason |
| --- | --- | --- |
| The session expired | Any part | 4401 `session_expired` |
| Lost authority | Authority check | 4403 `session_terminal` |
| Failed voice model | Voice relay | 4502 `model_unavailable` |
| Time limit of a caller voice call | Caller voice endpoint | 1000 `time_limit` |

A session that is marked as ended keeps that mark. An expiry that is noticed before the mark is
passed on; one that comes after it changes nothing.
