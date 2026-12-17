"""The edit decision list. All offsets are seconds in the 48 kHz masters.

Breaks are pairs of word count and time since the start of the trimmed take.
The same events drive camera cuts, physical props, music and sound effects.
"""

CUTS = {
    "launch": dict(
        duration=55,
        starts=[
            .15, 4.74, 5.73, 9.91, 11.79, 13.39, 17.98, 21.54, 23.86,
            25.34, 27.77, 28.46, 29.30, 31.21, 33.55, 36.32, 40.54,
            43.63, 44.98, 46.15, 47.26, 48.62, 50.44,
        ],
        breaks={
            "L01": [(3, 1.04), (8, 2.95)], "L03": [(2, 1.85)],
            "L06": [(3, 1.15), (5, 2.28)], "L07": [(3, 1.86)],
            "L08": [(2, .55)], "L15": [(3, 1.18)], "L16": [(2, .88)],
        },
        cues=dict(
            switch=2.82, reveal=11.68, title=22.58, size=23.65, compress=25.3,
            comparison=27.82, memory=33.1, chart=35.2, proof=38.4, invoice=40.20,
            printer=42.40, receipt=44.65, tear=51.56, logo=51.78, endcard=51.78,
        ),
    ),
    "teaser": dict(
        duration=15,
        starts=[.12, 2.44, 5.28, 9.58],
        breaks={"T01": [(4, .86)], "T02": [(4, 1.28)], "T03": [(2, .93)], "T04": [(4, 1.54)]},
        cues=dict(
            suggestion=5.23, notifications=8.17, printer=8.53, reaction=9.53,
            tear=9.49, logo=13.02, endcard=13.02,
        ),
    ),
}
