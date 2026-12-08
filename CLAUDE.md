# Claude Code instructions

All project instructions live in AGENTS.md so every coding agent reads the same file.

@AGENTS.md

## Claude-specific rules
- **Never commit to GitHub.** Do not run `git commit`, `git push`, `gh pr create` or any other
  command that writes to GitHub or the git history. Leave all changes uncommitted, then give a
  summary and a suggested commit message. The developer reviews, commits and pushes.
- **Frontend design:** before designing or changing any UI (pages, components, layouts, styling,
  animations), load and follow the `/apple-design` skill.
