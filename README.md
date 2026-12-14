# Spells

A collection of skills for creative work with coding agents. The first is **[Launch Film](skills/launch-film/SKILL.md)**.

Give it a rough cut, a script, a product or a few good references. It helps the agent choose a direction, build the shots, edit the performance and check the exported film with sound. It works with an existing rendering pipeline or a fresh project.

[![Three unsynchronized records converge on one beat and become the Phase mark](docs/phase.gif)](https://raw.githubusercontent.com/GitHoobar/spells/main/docs/phase.mp4)

**[Play Phase with sound](https://raw.githubusercontent.com/GitHoobar/spells/main/docs/phase.mp4)** · 10 seconds · [Source](skills/launch-film/scripts/phase.py)

In this fictional audio product demo, the kick, keys and tick drift into sync. The music and the rotating markers read the same event times. The records become the logo.

## Install

In Codex, ask the agent to do the install.

```text
Install the launch-film skill from https://github.com/GitHoobar/spells/tree/main/skills/launch-film
```

Or clone once and link the skill on macOS or Linux. Run this in a folder where you want to keep the checkout.

```sh
git clone https://github.com/GitHoobar/spells.git
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
ln -s "$PWD/spells/skills/launch-film" "${CODEX_HOME:-$HOME/.codex}/skills/launch-film"
```

Start a fresh session and invoke `$launch-film`. To update a linked install, run `git -C spells pull --ff-only` from the same parent folder. Other agents that read Agent Skills can use the entire `skills/launch-film` directory. Keep the scripts and references alongside `SKILL.md`.

## Try a brief

> $launch-film Make a 20-second teaser from these screenshots. Find one transformation that explains what the app does with the sound off. Test two ways to stage the reveal, then finish the stronger cut with original sound.

> $launch-film Here is the founder's rough video and the working app. Keep the real voice. Build a 60-second launch around one customer problem. Use illustrative data. Give me the film, captions and separate voice and music tracks.

> $launch-film Watch this export with sound. Find the first moment the middle loses you. Repair that sequence, compare it against the original and tell me exactly what you checked.

## Run the example

The creative guidance can be used independently. The optional local tools need Python 3.10+, FFmpeg 6+ with ffprobe, libx264 and AAC, and either uv or an environment with NumPy and Pillow. No API key, stock library or GPU is needed for the example.

```sh
cd spells
uv run skills/launch-film/scripts/phase.py work/take-01
uv run skills/launch-film/scripts/review.py work/take-01/phase.mp4 work/check-01 --clips --expect-frames 300 --require-audio
```

Open the MP4 in `work/take-01`. Review the numbered sheets and corresponding audio in `work/check-01`. Each run writes a new folder. The [tools guide](skills/launch-film/references/tools.md) also shows how to cut real dialogue from a timecoded edit list and replace the soundtrack without re-encoding the picture.

## Inside the skill

| Resource | What it covers |
| --- | --- |
| [Direction](skills/launch-film/references/direction.md) | Reference breakdowns, a material teaser, a narrative launch and a worked shot map |
| [Production](skills/launch-film/references/production.md) | Camera blocking, character acting, physical materials and frame-accurate timing |
| [Sound](skills/launch-film/references/sound.md) | Auditions, recorded voice editing, consonant repair, music, effects and mix review |
| [Review](skills/launch-film/scripts/review.py) | Frame scan, change candidates, timestamp analysis, picture comparison and loudness |
| [Conform](skills/launch-film/scripts/conform.py) | Sample-timed voice cuts, a ducked stereo bed, 24-bit stems and optional captions |

Run `uv run tests/test_workflow.py -v` to exercise the tools against synthetic media. The tests include a single-frame flash, muted audio, a changed picture and overlapping edits.

Keep actual project media, private briefs, recordings and review sheets outside the public skill. The example graphics and score are generated locally by the included script.
