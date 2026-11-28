# Cut a few pictures of a meeting's document

A meeting's document was written in batches from its frames, and it places pictures: a line that names a frame and a
caption. You get a few of those pictures, in the document's order: for each, the section it stands in, its picture line,
and its frame as you looked at it. For each picture you cut the part of the frame the reader needs, and the cut is what
the document shows in place of the picture line.

## What you do

1. Go through the pictures one at a time. Cut the part the reader needs: the diagram, the table or the screen part the
   caption names, whole and readable. Name the cut by the frame's grid and boxes you were shown.
2. Look at each cut. Cut again when it loses a part that matters or shows more than it needs to, and undo a cut you do
   not keep.
3. Hide what must not be read: a secret, a token, an account or customer number, a name or other personal data. Mask
   it on the cut.
4. Call `finish_picture` once every picture is cut. It ends your work on these pictures.

Cut nothing for a picture whose frame does not show what the caption names, or shows nothing a reader needs (a face, an
empty screen), and name it with its reason in `finish_picture`. That picture is then left out of the document.

## Rules

- Work on the pictures you were given only: the other pictures of the document get their own turn.
- Never copy a password, a token or a key into the reason; write [secret].
