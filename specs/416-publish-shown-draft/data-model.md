# Data model: Publish only the draft that the page shows

No stored field or format changes. Only what is sent changes:

| Value | From | Used for |
| --- | --- | --- |
| Draft ID | The draft that Releases shows | Check and publish |
| Version | Read together with that draft; valid for 15 minutes | Check on Releases |
| Checked version | Answer of the check, as before | Publish, update, review request |
| Item name | The refused configuration; absent if there is none or it was refused | Sentence after a refused update |
