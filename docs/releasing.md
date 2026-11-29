# Prepare a browser player release

The player is a static site in `web/`. Users supply their own matching
Windows CD files. The site contains no original media or research listings.

## Validate the tagged contents

From a clean checkout, run:

```sh
git diff --check
tests/check_web_tree.sh
python3 -m unittest discover -s tests
tests/browser/check_web.sh ~/nwo-staging/game
```

If the release changes startup or artwork handling, also run the
`allowed` and `no-art` smoke modes in the [preview guide](web-player.md).
Test the picker, original title and editor, uninterrupted view switching,
sample audition, and fixed playback with seeking. Record the operating
system and browser tested.

## Publish only a designated release

Follow the [Pages setup and trigger instructions](web-player.md#publish-only-on-a-designated-release).
Publish a stable `vMAJOR.MINOR.PATCH` release against the exact tested commit.
No installer or player ZIP is needed. Once Pages is deployed, open the
site signed out and check the picker and playback before sharing the link.

Changing repository visibility is separate from publishing the site.
Before making the repository public, review Git history and its author
and committer information, branches and tags, as well as assets, issues,
pull requests, and Actions artifacts. GitHub's automatically generated
source archives include the checked-in annotated original code listings.
The Pages deployment contains only the allowed files from `web/`.
