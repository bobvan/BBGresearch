# Images

Photographs and figures referenced from `docs/`, and available to the blog.

**This repository is intended to go public, and a private→public flip exposes the entire
history — including every image ever committed.** So before adding one:

- **Look at the whole frame, not the subject.** A photograph of a NIC also photographs the
  bench behind it: labels, screens, handwriting, serial numbers, other people's equipment.
  Crop or reshoot rather than commit and regret.
- **No screenshots of a terminal** unless the hostnames, paths and prompts in it have been
  checked one by one. A prompt string is a hostname.
- **Nothing identifying a person or a site.**

## Naming

`<subject>-<what-it-shows>.jpg`, lower case, hyphens. The filename appears in the published
page's URL, so it is part of the public record too.

Current expected contents:

| file | what it must show |
|---|---|
| `i210-t1-sdp-header.jpg` | the 6-pin header with **pin 1 identifiable** — a reader wiring from the table needs the orientation, and "across then down, RJ45 to the left" is only unambiguous with a picture |
| `i210-t1-flash-trace.jpg` | the W25Q16JV, with the trace from header pin 6 to its pin 5 visible |

Both are for [the SDP header write-up](../reference/i210-t1-sdp-header.md).
