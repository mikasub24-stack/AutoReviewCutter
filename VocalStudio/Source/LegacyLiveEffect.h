#pragma once
#include "LegacyLiveState.h"
#include <juce_audio_processors/juce_audio_processors.h>
#include <memory>

class LegacyLiveEffect {
public:
    ~LegacyLiveEffect();
    LegacyLiveEffect(const LegacyLiveEffect&)=delete;
    LegacyLiveEffect& operator=(const LegacyLiveEffect&)=delete;
    static std::unique_ptr<LegacyLiveEffect> open(const juce::File&,live2024::LegacyBank,double,int);
    bool prepare(double,int);
    void release();
    void reset();
    bool process(juce::AudioBuffer<float>&,int);
    int latency() const;
    int inputs() const;
    int outputs() const;
    bool hasEditor() const;
    std::unique_ptr<juce::Component> createEditor();
private:
    LegacyLiveEffect();
    struct Data;
    class Editor;
    std::unique_ptr<Data> data;
};
