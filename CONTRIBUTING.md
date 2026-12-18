# Contributing

Bug fixes, better docs and support for more setups are welcome. For anything larger (a new stage, a new
service, a change in what the pipeline does on its own), open an issue first so we can agree on the approach.

## Pull requests

1. Fork the repo and work on a branch.
2. Keep each pull request to one change, and fill in the template.
3. Run the checks, with new files already added to git:

   ```bash
   python3 .github/scripts/check.py
   ```

   They need Python 3.10+, Pillow and git, and no keys or network. GitHub also runs ShellCheck.
4. Wait for review. Every pull request needs the owner's approval and passing checks before it's merged,
   and new commits need a new approval. On pull requests from forks, the checks start once the owner allows them.

To try a change for real, make a test channel with `python3 tools/init_channel.py create ~/test-channel`.
The voice and upload steps spend credits and use your own accounts.

## Rules for the engine

- The Python standard library and Pillow only, plus ffmpeg and Chrome. No new dependencies.
- It runs on macOS and Ubuntu, and paths may contain spaces.
- Nothing specific to one channel: names, colors, style and topics come from `channel.json` and `channel/`.
- Never print or log keys, tokens or request URLs that carry them.
- Uploads start private. Don't weaken the fact-check, the license checks or the synthetic-voice disclosure.
- Update `tools/ENGINE.md` when a command, setting or behavior changes.

Never commit keys, tokens, media or a real channel's content. `.gitignore` is an allowlist, so a new
top-level file or folder has to be added there.

## Security problems

Don't open a public issue. Use **Report a vulnerability** on the repo's
[Security tab](https://github.com/sonik19/yt-automation/security).

Contributions are licensed under the repo's [Apache 2.0 license](LICENSE).
