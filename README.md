# app-updater

"Check for updates" for Windows apps written in Python and published as GitHub
releases. One module, `updater`, with no dependencies.

It is shared by [Desk Clock](https://github.com/tirlibibi17/desk-clock),
[QuickSwitch](https://github.com/tirlibibi17/quickswitch-py),
[Wireproxy UI](https://github.com/tirlibibi17/wireproxy-ui),
[Replicon Export](https://github.com/tirlibibi17/replicon-export) and
[Toolbox](https://github.com/tirlibibi17/toolbox).

## Use it in an app

Add this line to the app's `requirements.txt`:

```
app-updater @ https://github.com/tirlibibi17/app-updater/releases/latest/download/app-updater.tar.gz
```

Each build of the app on GitHub then takes the latest release of the updater.
The build log shows which one, for example `app-updater-1.0.0`.

On your own PC, pip keeps the copy it already has. To get the latest one:

```
pip install --force-reinstall --no-cache-dir -r requirements.txt
```

To keep an app on one version, replace `latest/download` with
`download/1.0.0`.

```python
from updater import Updater

updater = Updater("Desk Clock", "tirlibibi17/desk-clock", __version__,
                  "DeskClock-Setup-{version}.exe", state_path, quit_app, log)
updater.start_daily_check(on_start=True)     # silent unless there is an update
updater.check_in_background(manual=True)     # "Check for updates..." menu
```

Messages are in English, or in French with `lang="fr"`. The text at the top of
`updater.py` explains how the check and the installation work.

PyInstaller finds the module by itself if the app imports it normally.

`Releases` is the part that talks to GitHub. Use it alone to look at the
releases of another app:

```python
from updater import Releases

releases = Releases("tirlibibi17/desk-clock", "DeskClock-Setup-{version}.exe")
tag = releases.latest_tag()
path = releases.download_installer(tag)      # checked against SHA256SUMS.txt
```

For a private repository, add `token=`: a
[fine-grained token](https://github.com/settings/personal-access-tokens) that
can read the **Contents** of that repository, and nothing else. Never write it
in the code or pack it in an `.exe`. [Toolbox](https://github.com/tirlibibi17/toolbox)
keeps it in Windows Credential Manager. `Updater` itself has no token, so an app
in a private repository leaves its updates to Toolbox.

`github_get(path, token)` opens any other address of the GitHub API. Both raise
`GitHubError` when GitHub refuses the token.

## What each release must contain

- A tag such as `1.2.0` or `v1.2.0`.
- An Inno Setup installer with the name given to `Updater`. It must accept
  `/RELAUNCH=1`, which asks it to start the app at the end.
- `SHA256SUMS.txt`, with one `<sha256>  <file name>` line for each file.

## Deliver a change to the apps

1. Change `updater.py` here and push. The tests run on GitHub.
2. Publish a release here with a new tag such as `1.0.1`. The tests run again,
   then the build attaches `app-updater.tar.gz`. Wait for it: until then, the
   apps cannot be built.
3. Publish a new release of each app. The updater is packed inside each
   `.exe`, so installed copies keep the old one until then.

The release notes are written from the commit titles, here and in the apps. When
an app is released with another version of the updater than the time before, its
notes also list the changes made here. `tools/release_notes.py` does this: the
apps have a copy of it, so change it here first, then copy it.

### Publish a release from a PC

```
python tools/new_release.py
```

The script asks which number to increase (patch, minor or major), then
publishes the release with [GitHub CLI](https://cli.github.com) (`gh`), signed
in with `gh auth login`. The release contains what is on GitHub, so push your
changes first. Add `--dry-run` to publish nothing.

## License

MIT, see [LICENSE](LICENSE).
