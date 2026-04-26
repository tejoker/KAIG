# Git Bootstrap Notes

The repository was initialized with `git init`, but no initial commit exists yet.
Until the first commit is created, `git status` will show the whole project as
untracked.

## Before First Commit

Run:

```bash
git status --short
python -m unittest discover -s tests
make validate
make atlas-smoke
```

Check that `.env` is not listed. It should stay ignored.

## Suggested First Commit Scope

The first commit can include the full project baseline:

- docs
- scripts
- schema
- seed data
- tests
- source packets
- workflow config
- `Makefile`
- `.env.example`
- `.gitignore`

Do not commit:

- `.env`
- virtual environments
- dry-run packet files
- local editor folders

## Suggested Commit Message

```text
Initialize KAIG evidence graph and Atlas backend
```

Do not push until you have checked the remote target and branch name.
