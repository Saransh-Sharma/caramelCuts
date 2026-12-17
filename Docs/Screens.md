# Caramel Lab and The Listening Bench

[Project home](../README.md) · [App guide](../CaramelLab/README.md) · [Verification](../Reports/Build-6.md)

## Studio on macOS

The Coffee break script with Core 4D, the Reference schedule and Adaptive playback. The bars are peaks from the finished take. The left rail switches workspaces and the inspector holds the controls that affect the next reading.

![Mac Studio with the completed Coffee take and voice inspector](Images/Mac-Studio.png)

Studio keeps the same keyboard commands in dark appearance. Models shows the local storage cost, the selected edition and the source of its listening evidence.

<img src="Images/Mac-Dark.png" width="48%" alt="Studio in dark appearance with the Wrong car script"> <img src="Images/Mac-Models.png" width="48%" alt="Mac model library with four installed editions">

## iPhone

Listen to the same line recorded with three editions before importing a package. The editor keeps generation within thumb reach. The script picker includes 32 readings. Blind voting stays locked until both clips have played.

<img src="Images/iPhone-Welcome.png" width="24%" alt="Welcome sheet with three playable iPhone examples"> <img src="Images/iPhone-Studio.png" width="24%" alt="Compact Studio showing script cues and generation controls"> <img src="Images/iPhone-Scripts.png" width="24%" alt="Dark script browser with a dial and search"> <img src="Images/iPhone-Compare.png" width="24%" alt="Anonymous players A and B before voting">

## iPad

The sidebar keeps Studio, Compare, Benchmarks and Models in reach. The voice and playback controls move into a sheet when the window has less room. Each comparison identifies the recording source before the pair is shuffled.

<img src="Images/iPad-Studio.png" width="32%" alt="Portrait iPad Studio with a script and fixed generation action"> <img src="Images/iPad-Compare.png" width="32%" alt="Dark iPad comparison screen with Mac reference audio and a WAV importer"> <img src="Images/iPad-Models.png" width="32%" alt="iPad model library with a searchable catalog">

The welcome sheet was captured in the Release app. The other mobile screens use the same views with a test driver and four local packages. These are iOS 26.5 simulator views. The audio in the welcome sheet was recorded separately on a physical iPhone 15 Plus. See the [test record](../Reports/Build-6.md) for hardware coverage.

## Resizing and larger text

At 1,210 points wide, Studio shows a persistent voice inspector and a sidebar. At 507 points, the voice controls move into the scrollable editor and generation stays under the script. Larger accessibility text stacks the heading, model and audio format.

<img src="Images/iPad-Wide.png" width="72%" alt="Wide iPad Studio showing the voice inspector beside the script"> <img src="Images/iPad-Split.png" width="26%" alt="Dark split view layout with the primary action above bottom navigation">

<img src="Images/Large-Type.png" width="30%" alt="Studio at the second accessibility type size with a stacked heading and large controls">

These checks use the app’s SwiftUI views hosted at fixed sizes in the iPad simulator. They test layout at each width. Device rotation, the keyboard and external displays still need hands-on testing.

## The Listening Bench

Open [the dashboard](../Reports/index.html) from disk. Choose a passage and voice, then compare a Caramel Cuts edition with Cloudy’s original. The source label identifies the recording. A separate evidence label describes what has been measured for the package.

![Mac pilot comparison with independent players and aligned waveforms](Images/Listening-Bench.png)

The [standalone study](../Reports/Upgrade.html) keeps the source mapping hidden while you listen. Use the same audio route and volume for both takes. Listen for skipped words and changes of pace, then reveal the pair.

![Anonymous comparison with equal-sized A and B players in dark appearance](Images/Blind-listening.png)
