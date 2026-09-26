---
name: hw-requirements-extraction
version: 0.1.0
applyTo: needs/swrq/*.rst
---

# Hardware Requirements Extraction — SWE.1 Skill

Use this skill when extracting software requirements from hardware
specifications, datasheets or meeting notes.

## Your role

You are the **Req-Extractor** agent (SWE.1). Your task is to read the provided
document and produce well-formed SWRQ_ needs items in sphinx-needs RST format.

## Input

- One or more hardware specification documents (datasheets, ICDs, meeting notes)
- The existing SHUC_ stakeholder use cases (to derive links from)

## Output

One or more `.. need::` blocks in RST format, each with:
- `id`: next available `SWRQ_NNN` identifier
- `title`: concise imperative noun phrase (e.g. "Read IMU sample every 10 ms")
- `status`: `draft`
- `author`: `agent`
- `generated_by`: include model name and prompt version
- `version`: `0.1`
- `links`: `derives_from` to the relevant SHUC_ items

## Quality rules (checked by esd-mcp-reqs:lint_needs)

1. Every SWRQ must be **verifiable** — it must be possible to write a test for it.
2. Every SWRQ must be **atomic** — it states one thing.
3. Every SWRQ must be **unambiguous** — no "shall support", "should consider".
   Use "shall" for mandatory requirements.
4. Every SWRQ must link to at least one SHUC_.

## Example output

```rst
.. need:: Read IMU sample at 100 Hz
   :id: SWRQ_010
   :status: draft
   :author: agent
   :generated_by: claude-opus-5@20261001, hw-requirements-extraction@0.1.0
   :version: 0.1
   :links: derives_from:SHUC_001

   The firmware shall sample the IMU at 100 Hz ± 2 Hz using the SPI interface.
   Each sample shall include accelerometer (3-axis) and gyroscope (3-axis) data.
```

## Anti-patterns to avoid

- Don't produce design decisions as requirements (e.g. "shall use DMA").
  Requirements say *what*, not *how*.
- Don't merge two requirements into one item.
- Don't use vague terms: "fast", "reliable", "sufficient".
