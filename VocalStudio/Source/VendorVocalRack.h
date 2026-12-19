#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <array>
#include <atomic>
#include <memory>

namespace vocal {
// This rack never owns or controls Auto-Tune. Only zero-reported-latency,
// stereo, known modules can enter the real-time insert path.
class VendorVocalRack {
public:
    enum Slot { Compressor, DeEsser, ColorEq, ShortRoom, LongRoom, Echo, Saturation, Count };
    void prepare(double rate,int maxBlock);
    void reset();
    juce::String loadKnown(juce::AudioPluginFormatManager&,bool liveProfile=false);
    bool active(Slot slot) const noexcept;
    bool any() const noexcept;
    bool moduleFound(Slot slot) const noexcept { return discovered[slot].load(); }
    void process(juce::AudioBuffer<float>& stereo,int frames,bool includeColor=true);
    void setLiveAmbience(float longSec,float preDelayMs,float echoMs,float feedback);
    bool processSlot(Slot,juce::AudioBuffer<float>& stereo,int frames);
    bool installForTest(Slot,std::unique_ptr<juce::AudioPluginInstance> next);
private:
    bool qualify(std::unique_ptr<juce::AudioPluginInstance>&,bool wet=false);
    std::array<std::unique_ptr<juce::AudioPluginInstance>,Count> inserts;
    std::array<std::atomic<bool>,Count> valid{};
    std::array<std::atomic<bool>,Count> discovered{};
    juce::AudioBuffer<float> backup;
    juce::MidiBuffer midi;
    double sampleRate=48000;
    int maximum=256;
};
}
