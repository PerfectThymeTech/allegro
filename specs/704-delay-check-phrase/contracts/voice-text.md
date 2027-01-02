# Contract: the shipped voice text

Each rule is one line of the text. This line replaces the one that starts with "React first":

```text
- React first to what the caller said, in one to four fresh words, never the same twice in a row, or start with the answer if you have it. Examples, not phrases to repeat: a problem "Oh no, a leak.", thanks "Gladly.", a question "Of course.", "Okay, your invoice." or "Mm-hmm.", a number "Got it."
```

This line replaces the one that starts with "Mention checking":

```text
- When you hand over a request, say only this reaction, then stay silent until the application sends text. Until then, never say that you check, look, confirm or book something, or need a moment. Wrong: "Sure, let me check that for you." Right: "Of course."
```

The whole text has 2,393 bytes, at most 2,400 are allowed, and both applications ship it byte for byte the same.

Compatibility: The request to the voice service and all its fields stay the same. Published versions keep their stored text, and every earlier shipped text is still recognized.
