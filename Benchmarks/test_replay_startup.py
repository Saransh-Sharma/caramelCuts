"""Run on macOS with python3 -m unittest discover -s Benchmarks -p test_replay_startup.py."""
import unittest
from replay_startup import layouts, native, prior, replay, archived, PHONE


def trace(seconds, times, **extra):
    return dict(audio_seconds=seconds, chunks=len(times), chunk_ready_ms=times,
                generation_ms=times[-1] + 2, **extra)


class Lengths(unittest.TestCase):
    def test_coffee_and_standard_final_patch(self):
        coffee = trace(2.4, list(range(8)))
        self.assertEqual(list(layouts(coffee, True, 1)), [(0,)])
        self.assertEqual(list(layouts(coffee, False, 1)), [(7,)])
        self.assertEqual(list(layouts(trace(2.72, list(range(9))), True, 1)), [(0,)])
        self.assertEqual(list(layouts(trace(0.64, [1, 2, 3]), True, 1)), [(0, 2)])
        self.assertEqual(list(layouts(trace(0.16, [1]), True, 1)), [(0,)])

    def test_ambiguous_or_recorded_lengths(self):
        sample = trace(0.96, [10, 20, 30, 40])
        self.assertEqual(list(layouts(sample, True, 2)), [(0, 1), (0, 2), (0, 3)])
        sample['chunk_frames'] = [7680, 15360, 7680, 15360]
        self.assertEqual(list(layouts(sample, True, 2)), [(0, 2)])
        sample['chunk_frames'][0] = 1
        with self.assertRaises(ValueError):
            list(layouts(sample, True, 2))

    def test_reject_inconsistent_lengths(self):
        for sample in [trace(0.30, [20]), trace(0.64, [20]), trace(0.32, [20])]:
            with self.assertRaises(ValueError):
                list(layouts(sample, True, 1))
        self.assertEqual(prior('Okay <p:200> ha! <p:900>', 2), 2740)


class OfflineGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compiler = native()
        cls.run_gate = staticmethod(cls.compiler.__enter__())

    @classmethod
    def tearDownClass(cls):
        cls.compiler.__exit__(None, None, None)

    def test_known_short_opening_and_late_tail(self):
        result = replay(self.run_gate, trace(0.8, [50, 200, 900]), 'Hello.',
                        early=True, segments=1, beats=1)
        self.assertEqual(result['rawGap'], [370, 370])
        self.assertEqual(result['required'], [420, 420])
        # The final chunk is below the 960 ms recovery threshold, so it
        # resumes at generation completion, two ms after its arrival.
        self.assertEqual(result['adaptiveGap'], [372, 372])
        self.assertEqual(result['start'], [50, 50])

    def test_short_take_until_generation_end(self):
        result = replay(self.run_gate, trace(0.16, [250]), 'Hello.',
                        early=True, segments=1, beats=1)
        self.assertEqual(result['start'], [252, 252])
        self.assertEqual(result['adaptiveGap'], [0, 0])
        self.assertEqual(result['reserve'], [160, 160])

    def test_invalid_arrivals(self):
        with self.assertRaises(ValueError):
            replay(self.run_gate, trace(0.48, [350, 200]), 'Hello.',
                   early=True, segments=1, beats=1)

    @unittest.skipUnless((PHONE / 'wrong-car-b4/preview.json').exists(), 'No archived device data')
    def test_archived_bounds(self):
        rows = [replay(self.run_gate, m, text, **opts) for _, _, m, text, opts in archived()]
        self.assertEqual(len(rows), 11)
        self.assertEqual(rows[-1]['layouts'], 234136)
        for row in rows:
            self.assertEqual(row['adaptiveGap'], [0, 0])
            self.assertGreaterEqual(row['start'][0], row['raw'])
            self.assertLessEqual(row['start'][1], row['full'])
            for raw, required in zip(row['rawGap'], row['required']):
                self.assertAlmostEqual(raw, required - row['raw'])
        self.assertLess(rows[-1]['start'][1], rows[-1]['full'] / 2)


if __name__ == '__main__':
    unittest.main()
