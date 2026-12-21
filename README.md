# monkeyimage

The operator's Fedora Sway Atomic image (Monkeyworks), built with [BlueBuild](https://blue-build.org). It is the
system layer (`/usr` and `/etc`), the same on every machine. The repo also builds devbox, the operator's dev box
image for distrobox.

```
recipes/recipe.yml ──► BlueBuild (build.yml) ──► ghcr.io/matta-kelly/monkeyimage ──► rpm-ostree on each machine
devbox/Containerfile ──► devbox.yml ──────────► ghcr.io/matta-kelly/devbox       ──► distrobox
```

Both images are signed with the same key (`cosign.pub`).

## What is where

| Path | What it is |
| --- | --- |
| `recipes/recipe.yml` | The recipe: the base (Fedora Sway Atomic 44), the build stages, the packages, the units |
| `files/system/` | Files copied to `/` in the image |
| `docs/` | How the machine works. Copied into the image at `/usr/share/doc/monkeyworks/` |
| `devbox/Containerfile` | devbox, on Universal Blue's Arch toolbox: every dev tool |
| `scripts/check.sh` | The check set |

Start with the docs:

- `docs/monkeyworks.md`: the map of every note
- `docs/monkeyimage.md`: what goes in the image and why, and how it is built, signed and published
- `docs/setup.md`: how to install a machine and set up a person
- `docs/AGENTS.md`: the rules for an agent on the machine

The repo is public. Nothing that names the network or is personal goes in it: that goes in each person's dotfiles.

## Work on it

| Command | What it does |
| --- | --- |
| `just check` | `scripts/check.sh`: no em-dash in a note, hadolint on devbox, each enabled unit has a source, and the recipe is valid |
| `just generate` | `bluebuild generate` on a copy of the tree, to check the recipe. Needs the network |

The `checks` job runs the same file. The ruleset on main requires it on the exact commit.

## Ship

| Image | Builds | Tags |
| --- | --- | --- |
| `ghcr.io/matta-kelly/monkeyimage` | Each push (except a change to only `README.md` or devbox), each pull request, and daily at 06:00 UTC | `latest`, `<commit>-44`, `pr-<n>-44` |
| `ghcr.io/matta-kelly/devbox` | Each push that changes devbox, and daily at 05:00 UTC. Only main pushes it | `latest`, the day, `<commit>` |

A machine takes the image by `rpm-ostree rebase` (the two steps are in `docs/setup.md`), then gets each new build
by its normal update.
