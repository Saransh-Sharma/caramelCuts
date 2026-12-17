#include "../App/AudioRing.h"
#include <assert.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>

static void raw(void) {
    assert(!labCreate(0));
    LabRing *q = labCreate(6);
    float samples[4] = {1,2,3,4}, out[6];
    labRender(q, out, 4);
    assert(labSnapshot(q).firstRender == 0);
    assert(labWrite(q, samples, 4));
    assert(!labWrite(q, samples, 4));
    labRender(q, out, 3);
    assert(out[0]==1 && out[2]==3);
    assert(labWrite(q, samples, 4));
    labRender(q, out, 6);
    assert(out[0]==4 && out[1]==1 && out[4]==4 && out[5]==0);
    assert(labSnapshot(q).gaps==0);
    labRender(q, out, 3);
    assert(labWrite(q, samples, 4));
    labRender(q, out, 3);
    LabAudioStats s = labSnapshot(q);
    assert(s.gapFrames==4 && s.gaps==1 && s.firstSpeech>0 && s.maxQueued==5);
    assert(s.startupFrames==4 && s.minCushion==0);
    labCancel(q);
    labRender(q, out, 1);
    assert(labSnapshot(q).cancelled>0 && out[0]==0);
    assert(!labWrite(q, samples, 1));
    labDestroy(q);
}

static void adaptive(void) {
    LabRing *q = labCreate(8);
    float samples[] = {0, 0.0001f, -0.001f, 0.2f, 0.3f}, out[8];
    labPrime(q, 4);
    assert(labWrite(q, samples, 3));
    labRender(q, out, 8);
    assert(labWrite(q, samples+3, 2));
    labRender(q, out, 8);
    LabAudioStats s = labSnapshot(q);
    assert(!s.firstRender && !s.consumed && !s.gaps && s.minCushion==UINT64_MAX);
    for (int i=0; i<8; ++i) assert(out[i]==0);
    labStart(q);
    labRender(q, out, 7);
    s = labSnapshot(q);
    assert(s.startupFrames==5 && s.consumed==5 && s.gapFrames==0);
    assert(s.firstSpeech - s.firstRender == 2000000000ull / 48000);
    assert(s.lastBufferEnd - s.firstRender == 5000000000ull / 48000);
    for (int i=0; i<5; ++i) assert(out[i]==samples[i]);
    assert(labWrite(q, samples+3, 2));
    labRender(q, out, 5);
    assert(out[0]==0 && labSnapshot(q).consumed==5);
    assert(labWrite(q, samples+3, 2));
    labRender(q, out, 5);
    assert(out[0]==0.2f && out[3]==0.3f && out[4]==0);
    assert(labSnapshot(q).gapFrames==7 && labSnapshot(q).gaps==1);
    assert(labWrite(q, samples+4, 1));
    labEnd(q);
    assert(!labWrite(q, samples, 1));
    labRender(q, out, 5);
    assert(out[0]==0.3f && out[1]==0);
    labRender(q, out, 5);
    s = labSnapshot(q);
    assert(s.consumed==10 && s.written==10 && s.gaps==2 && s.gapFrames==8);
    labDestroy(q);
    q = labCreate(8);
    labPrime(q, 6);
    assert(labWrite(q, samples, 3));
    labEnd(q); // EOS before the preroll target must release every frame.
    labRender(q, out, 8);
    assert(labSnapshot(q).consumed==3 && out[2]==samples[2]);
    labDestroy(q);
}

static void startup(void) {
    LabStartup fast = {0}, warm = {0}, slow = {0}, story = {0};
    assert(labReadyToPlay(&fast, 50, 7680, 3000, 1));
    assert(!labReadyToPlay(&warm, 190, 7680, 4000, 1));
    assert(labReadyToPlay(&warm, 440, 15360, 4000, 1));
    assert(!labReadyToPlay(&slow, 500, 7680, 8000, 1));
    for (int i = 1; i <= 12; ++i)
        assert(!labReadyToPlay(&slow, 500 + 800*i, 15360, 8000, 1));
    // Synthetic 35 s script. Simulate thermal drift plus turn boundaries.
    double ready = 0, now = 730, needed = 0;
    for (int i=0; i<110; ++i) {
        if (i) now += 328 + 0.62*i + (i%22==0 ? 220 : 0);
        unsigned frames = i ? 15360 : 7680;
        if (!ready && labReadyToPlay(&story, now, frames, 42000, 5)) ready = now;
        double previousAudio = i ? 160 + (i-1)*320 : 0;
        if (now - previousAudio > needed) needed = now - previousAudio;
    }
    assert(ready >= needed && ready < now/2);
}

enum { total = 250000 };
static void *produce(void *context) {
    LabRing *q = context;
    for (int i=0; i<total;) {
        int n = 1 + i%17;
        if (i+n > total) n = total-i;
        float input[17];
        for (int k=0; k<n; ++k) input[k] = i+k+1;
        if (labWrite(q, input, n)) i += n;
        else sched_yield();
    }
    labEnd(q);
    return NULL;
}

static void concurrent(void) {
    LabRing *q = labCreate(127);
    pthread_t thread;
    assert(!pthread_create(&thread, NULL, produce, q));
    unsigned next = 1;
    while (next <= total) {
        float output[23];
        labRender(q, output, 23);
        for (int i=0; i<23; ++i) {
            if (!output[i]) break;
            assert(output[i]==next);
            ++next;
        }
        LabAudioStats s = labSnapshot(q);
        assert(s.written >= s.consumed && s.consumed == next-1);
        if (!output[0]) sched_yield();
    }
    assert(!pthread_join(thread, NULL));
    assert(labSnapshot(q).written==total);
    labDestroy(q);
}

int main(void) {
    raw();
    adaptive();
    startup();
    concurrent();
    puts("Audio ring tests passed");
}
