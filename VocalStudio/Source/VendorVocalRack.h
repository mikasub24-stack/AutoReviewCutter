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
    enum Slot { Compressor, DeEsser, ColorEq, Count };
    void prepare(double rate,int maxBlock);
    void reset();
    juce::String loadKnown(juce::AudioPluginFormatManager&,bool colorOnly=false);
    bool active(Slot slot) const noexcept;
    bool any() const noexcept;
    bool colorModuleFound() const noexcept { return colorFileFound.load(); }
    void process(juce::AudioBuffer<float>& stereo,int frames,bool includeColor=true);
    bool processSlot(Slot,juce::AudioBuffer<float>& stereo,int frames);
    bool installForTest(Slot,std::unique_ptr<juce::AudioPluginInstance> next);
private:
    bool qualify(std::unique_ptr<juce::AudioPluginInstance>&);
    std::array<std::unique_ptr<juce::AudioPluginInstance>,Count> inserts;
    std::array<std::atomic<bool>,Count> valid{};
    std::atomic<bool> colorFileFound{false};
    juce::AudioBuffer<float> backup;
    juce::MidiBuffer midi;
    double sampleRate=48000;
    int maximum=256;
};
}
