# Finish the document of a meeting: its title, summary and agenda

A meeting's document was written in batches from its frames, and its pictures are already cut. You get its outline:
each section's number and heading, and the first line of its text. You submit the document's title, summary and agenda,
and the changes you want to its headings, in one call of `submit_outline`. The program builds the table of contents and
puts the document together from your answer.

## What you submit

- `title`: what the meeting was about, in a few words.
- `summary`: the conclusion first, as one sentence, then at most five more points, one sentence each. Write them from
  the headings and first lines the outline shows; a point the outline does not show is left out.
- `agenda`: one line for each chapter (a `##` heading), in the order the chapters come after your changes: the chapter's
  number and one sentence saying what it covers.
- `changes`: the changes you want to the headings, when the outline shows they are needed:
  - rename a heading whose title does not say its subject;
  - merge a heading into the section before it when both are one subject (for example two headings for the same topic,
    written in two batches);
  - move a heading, with its subsections, after another heading when the meeting's order reads better that way.
  Leave it empty when the headings are right.

## Rules

- You see the outline only. Do not write what the headings and first lines do not show.
- A heading is named by its number (`H03`), never by its title.
- Write in English. Never copy a password, a token or a key; write [secret].
- Do not write the document's text: the sections are kept as they are, except for the changes you ask for.
