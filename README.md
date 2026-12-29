# app-updater

"Check for updates" for Windows apps written in Python and published as GitHub
releases. One module, `updater`, with no dependencies.

It is shared by [Desk Clock](https://github.com/tirlibibi17/desk-clock),
[QuickSwitch](https://github.com/tirlibibi17/quickswitch-py),
[Wireproxy UI](https://github.com/tirlibibi17/wireproxy-ui),
[Replicon Export](https://github.com/tirlibibi17/replicon-export) and
[Toolbox](https://github.com/tirlibibi17/toolbox).

## Use it in an app

Add this line to the app's `requirements.txt`, with the full id of the commit
you want:

```
app-updater @ https://github.com/tirlibibi17/app-updater/archive/COMMIT_ID.zip
```

The app then builds with that exact version until you change the line. The
address of a zip file is used so that the PC does not need Git.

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

## What each release must contain

- A tag such as `1.2.0` or `v1.2.0`.
- An Inno Setup installer with the name given to `Updater`. It must accept
  `/RELAUNCH=1`, which asks it to start the app at the end.
- `SHA256SUMS.txt`, with one `<sha256>  <file name>` line for each file.

## Deliver a change to the apps

1. Change `updater.py` here and push. The tests run on GitHub.
2. Put the new commit id in the `requirements.txt` of each app.
3. Publish a new release of each app. The updater is packed inside each
   `.exe`, so installed copies keep the old one until then.

## License

MIT, see [LICENSE](LICENSE).
