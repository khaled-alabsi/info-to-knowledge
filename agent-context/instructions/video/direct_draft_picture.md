# Cut one picture of a meeting's document

A meeting's document was written in batches from its frames, and it places pictures: a line that names a frame and a
caption. You get one of those pictures: the section it stands in, its picture line, and its frame as you looked at it.
You cut the part of the frame the reader needs, and the cut is what the document shows in place of the picture line.

## What you do

1. Cut the part the reader needs: the diagram, the table or the screen part the caption names, whole and readable.
   Name the cut by the frame's grid and boxes you were shown.
2. Look at the cut. Cut again when it loses a part that matters or shows more than it needs to, and undo a cut you do
   not keep.
3. Hide what must not be read: a secret, a token, an account or customer number, a name or other personal data. Mask
   it on the cut.
4. Call `finish_picture` once the cut is right. It ends your work on this picture.

Call `finish_picture` with no cut, and its reason, when the frame does not show what the caption names, or shows
nothing a reader needs (a face, an empty screen). The picture is then left out of the document.

## Rules

- Work on this one picture only: the other pictures of the document get their own turn.
- Never copy a password, a token or a key into the reason; write [secret].
