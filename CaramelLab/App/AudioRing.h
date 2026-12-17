#ifndef CARAMEL_AUDIO_RING_H
#define CARAMEL_AUDIO_RING_H
#include <stdbool.h>
#include <stdint.h>

typedef struct LabRing LabRing;
typedef struct {
    uint64_t written, consumed, firstRender, firstSpeech, cancelled, gapFrames, gaps;
    uint64_t minCushion, maxQueued, startupFrames, lastBufferEnd;
} LabAudioStats;

// One instance per utterance, accessed by the producer only. Zero initialize.
typedef struct {
    double firstMs, lastMs, firstDurationMs, generatedMs, recentRtf, longestGapMs;
    unsigned chunks;
} LabStartup;
bool labReadyToPlay(LabStartup *state, double arrivalMs, unsigned frames,
                    double expectedMs, unsigned beats);

LabRing *labCreate(unsigned capacity);
void labDestroy(LabRing *ring);
// Call labPrime once before attaching the renderer. Raw playback skips it.
void labPrime(LabRing *ring, unsigned recoveryFrames);
void labStart(LabRing *ring);
void labEnd(LabRing *ring);
bool labWrite(LabRing *ring, const float *samples, unsigned count);
void labRender(LabRing *ring, float *dest, unsigned count);
LabAudioStats labSnapshot(LabRing *ring);
void labCancel(LabRing *ring);
uint64_t labClock(void);
uint64_t labFootprint(bool peak);
uint64_t labHeadroom(void);
#endif
