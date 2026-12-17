#include "AudioRing.h"
#include <TargetConditionals.h>
#include <mach/mach.h>
#include <mach/mach_time.h>
#include <math.h>
#include <time.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>
#if TARGET_OS_IOS
#include <os/proc.h>
#endif

// Estimate the queue required to cover the remaining generation deficit.
// The first chunk includes prefill, so fit throughput only to later chunks.
// The slower of the recent and overall rates accounts for thermal drift.
// All of this runs on the producer, never the real-time audio thread.
bool labReadyToPlay(LabStartup *s, double arrivalMs, unsigned frames,
                    double expectedMs, unsigned beats) {
    if (!frames || !isfinite(arrivalMs) || arrivalMs < s->lastMs) return false;
    double durationMs = frames / 48.0;
    double interval = arrivalMs - s->lastMs;
    s->generatedMs += durationMs;
    s->lastMs = arrivalMs;
    if (++s->chunks == 1) {
        s->firstMs = arrivalMs;
        s->firstDurationMs = durationMs;
        // A 160 ms opening is followed by a 320 ms block. Only start
        // immediately if even the prefill rate can cover that with margin.
        return beats == 1 && expectedMs <= 10000 &&
               arrivalMs / durationMs * 320 + 40 <= durationMs;
    }
    double latest = interval / durationMs;
    s->recentRtf = s->chunks == 2 ? latest : 0.8 * s->recentRtf + 0.2 * latest;
    s->longestGapMs = fmax(s->longestGapMs, interval);
    double average = (arrivalMs - s->firstMs) / (s->generatedMs - s->firstDurationMs);
    double factor = fmax(average, s->recentRtf) * (expectedMs > 20000 ? 1.18 : 1.12);
    double remaining = fmax(0, expectedMs - s->generatedMs);
    double deficit = fmax(0, factor - 1) * remaining;
    double reserve = fmax(440, s->longestGapMs + 80);
    if (beats > 1) reserve += fmin(1800, 180.0 * (beats - 1));
    return s->generatedMs >= deficit + reserve;
}

// Single producer (synthesis) and single consumer (Core Audio). No locks,
// memory allocation, AVFoundation calls or logging in the render function.
struct LabRing {
    unsigned capacity, recoveryFrames;
    _Atomic uint64_t written, consumed, firstRender, firstSpeech, cancelled;
    _Atomic uint64_t gapFrames, gaps, minCushion, maxQueued, startupFrames, lastBufferEnd;
    _Atomic bool cancel, priming, ended;
    uint64_t pendingGap; // Render thread only.
    float pcm[];
};

uint64_t labClock(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }

LabRing *labCreate(unsigned capacity) {
    if (capacity == 0) return NULL;
    LabRing *r = calloc(1, sizeof(LabRing) + capacity * sizeof(float));
    if (r) { r->capacity = capacity; r->minCushion = UINT64_MAX; }
    return r;
}
void labDestroy(LabRing *r) { free(r); }

void labPrime(LabRing *r, unsigned recoveryFrames) {
    r->recoveryFrames = recoveryFrames < r->capacity ? recoveryFrames : r->capacity;
    r->priming = true;
}
void labStart(LabRing *r) { r->priming = false; }
void labEnd(LabRing *r) { r->ended = true; labStart(r); }

bool labWrite(LabRing *r, const float *x, unsigned n) {
    uint64_t w = r->written, queued = w - r->consumed;
    if (r->cancel || r->ended || !n || queued + n > r->capacity) return false;
    if (r->firstRender && queued < r->minCushion) r->minCushion = queued;
    if (queued+n > r->maxQueued) r->maxQueued = queued+n;
    unsigned offset = w % r->capacity;
    unsigned head = (n < r->capacity - offset) ? n : r->capacity - offset;
    memcpy(r->pcm+offset, x, head*sizeof(float));
    memcpy(r->pcm, x+head, (n-head)*sizeof(float));
    r->written = w + n;
    return true;
}
void labRender(LabRing *r, float *dest, unsigned n) {
    memset(dest, 0, sizeof(float)*n);
    if (r->cancel) {
        if (!r->cancelled) r->cancelled = labClock();
        return;
    }
    if (r->priming || !n) return;
    uint64_t c = r->consumed, available = r->written - c;
    // One real interruption instead of a series of short stutters. Count all
    // inserted silence, including recovery time. Always play a short final tail.
    if (r->pendingGap && available < r->recoveryFrames && !r->ended) {
        r->pendingGap += n;
        return;
    }
    unsigned count = (available < n) ? (unsigned)available : n;
    if (count) {
        uint64_t now = labClock();
        if (!r->firstRender) {
            r->startupFrames = available;
            r->firstRender = now;
        }
        if (r->pendingGap) {
            // Commit only when later audio arrives, excluding trailing quiet.
            r->gapFrames += r->pendingGap; r->gaps++; r->pendingGap = 0;
        }
        unsigned offset = c % r->capacity;
        unsigned head = (count < r->capacity-offset) ? count : r->capacity-offset;
        memcpy(dest, r->pcm + offset, head*sizeof(float));
        memcpy(dest + head, r->pcm, (count-head)*sizeof(float));
        if (!r->firstSpeech) {
            for (unsigned i = 0; i < count; i++) {
                if (fabsf(dest[i]) >= 0.001f) {
                    r->firstSpeech = now + (uint64_t)i * 1000000000ull / 48000; break;
                }
            }
        }
        r->lastBufferEnd = now + (uint64_t)count * 1000000000ull / 48000;
        r->consumed = c + count;
    }
    if (c + count) r->pendingGap += n - count;
}
LabAudioStats labSnapshot(LabRing *r) {
    // Read in this order so a concurrent writer/renderer cannot return
    // consumed > written and cause an unsigned subtraction trap in Swift.
    uint64_t consumed = r->consumed;
    uint64_t written = r->written;
    return (LabAudioStats){written, consumed, r->firstRender, r->firstSpeech,
        r->cancelled, r->gapFrames, r->gaps, r->minCushion, r->maxQueued,
        r->startupFrames, r->lastBufferEnd};
}
void labCancel(LabRing *r) { r->cancel = true; }

uint64_t labFootprint(bool peak) {
    task_vm_info_data_t info = {0};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    kern_return_t status = task_info(mach_task_self(), TASK_VM_INFO,
        (task_info_t)&info, &count);
    if (status != KERN_SUCCESS) return 0;
    return peak && count >= TASK_VM_INFO_REV3_COUNT ? (uint64_t)info.ledger_phys_footprint_peak : info.phys_footprint;
}
uint64_t labHeadroom(void) {
#if TARGET_OS_IOS
    return os_proc_available_memory();
#else
    return 0;
#endif
}
