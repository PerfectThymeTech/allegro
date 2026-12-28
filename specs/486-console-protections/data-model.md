# Data model

Nothing is stored. These are the values that pass through the app.

## Reply node

What the formatter sends to the page for an image. `address` is the image's address as the Markdown parser gives it.

| In the reply | Node |
| --- | --- |
| Image with a description | `a` with `href` = address, text = description |
| Image without one, or with spaces only | `a` with `href` = address, text = address |
| Image inside a link | the link's own `a`, with `href` = the link's address. Its text is all text inside it, with the description. If that is empty or only spaces, the text is the link's address |
| Link without text and without an image | as today |

- `ReplyNode.type`: `img` is no longer allowed, by the formatter or by the page.
- `ReplyNode.href`: the only attribute left. The page makes a link only for `https:` and shows the text otherwise, as today.
- The limits for nodes, depth and text stay. An address that is used as text counts as text.

## Browser error event

- `BrowserErrorEvent.event`: always `browser_error_reported`.
- `BrowserErrorEvent.outcome`: always `failure`, so it is logged as a warning.

It has the fields that every event of the console has (time, service, environment, new correlation ID, trace)
and nothing else.
