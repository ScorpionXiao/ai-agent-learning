---
name: study-notes
description: Write a study note about a code file or an AI concept and save it in the notes folder. Use when the user asks for study notes, a study note, revision notes, or to "make notes on" a file or topic.
---

# Study notes

The user is learning to build AI agents and already knows Python and C++.
Write notes they can revise from later without opening the source again.

## Steps

1. Work out the subject. If the user named a file, read it. If they named a
   concept, use what you know and any related files in this project.
2. Read `template.md` in this skill's folder and follow its structure exactly.
3. Save the note as `notes/<subject>.md` in the project root, with the subject
   in lowercase and hyphens (for example `notes/agent-loop.md`). Create the
   `notes` folder if it does not exist. If the file already exists, update it
   instead of creating a second one.
4. Reply with a link to the note and nothing else except the quiz questions
   from the note, so the user can test themselves straight away.

## Rules

- Keep the whole note under 60 lines.
- Explain each new term the first time it appears, in one plain sentence.
- When the subject is a code file, quote at most 10 lines of it, and choose
  the lines that carry the main idea.
- Do not give the quiz answers in your reply. They belong only in the note.
