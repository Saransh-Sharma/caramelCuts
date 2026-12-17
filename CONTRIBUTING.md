# Contributing to Bits & Breath

Use the [issue forms](.github/ISSUE_TEMPLATE/) to report a sound, performance or interface problem. A built-in script title, seed and exact settings make a take easier to reproduce. For a performance change, record the build, device, OS, package ID, manifest SHA-256, playback policy and thermal state. Distinguish measurements from estimates and simulator checks from physical device runs.

## Share safely

Public audio reveals the spoken text. Reproduce a problem with invented words and attach only material you can publish. Review exports and screenshots for personal paths, filenames, device identifiers and private content. Keep model weights, signing credentials and local recordings out of commits.

## Check a change

Use a clean checkout with Python 3.12, NumPy, SoundFile and libsndfile. The portable checks use committed evidence and need no model weights.

```sh
python Brand/generate.py --check
python Tests/check_brand.py
python Reports/build.py --mode snapshot
python Reports/upgrade.py
python Reports/cards.py --snapshot
python Reports/rank.py --snapshot
git diff --exit-code
```

Edit the shared artwork and palette under [Brand](Brand/) and run `python Brand/generate.py` to refresh generated assets. Keep display names separate from package IDs, hashes and saved report fields.

For [Caramel Lab](CaramelLab/README.md) changes, check narrow and wide layouts, light and dark appearance, larger text, keyboard navigation, VoiceOver and Reduce Motion. Blind comparisons must hide identities from both the screen and spoken labels until the vote is saved.

Keep each commit focused. In the pull request, describe how to repeat the checks and which devices you tested.

After a Release Mac build, run `CaramelLab/Tools/test_studio.sh` to exercise all 32 scripts, state restoration, model identity fallbacks, long audio and the blind voting gate without loading any model.
