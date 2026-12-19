#pragma once
#include "Live2024Preset.h"
#include "Dsp.h"
#include <juce_audio_processors/juce_audio_processors.h>
#include <memory>

class Live2024Rack {
public:
    static std::unique_ptr<Live2024Rack> load(const live2024::Profile&,juce::AudioPluginFormatManager&,
                                            double rate,int block,juce::String& report);
    ~Live2024Rack();
    void prepare(double rate,int block);
    void reset();
    bool ready() const noexcept {return checked;}
    int delaySamples() const noexcept {return phaseDelay+masterLatency;}
    void render(const float* mic,bool monitoring,float phoneGain,const juce::AudioBuffer<float>& beat,
                float* const* outputs,int channels,int frames);
    std::atomic<float> micPeak{0.f},mixPeak{0.f},fxPeak{0.f};
private:
    struct Insert {
        std::unique_ptr<juce::AudioPluginInstance> plugin;
        int in=2,out=2;
        bool process(juce::AudioBuffer<float>&,int,juce::MidiBuffer&);
        bool prepare(double,int);
        int latency() const{return plugin->getLatencySamples();}
    };
    using Chain=std::vector<Insert>;
    enum Bus {Mic,Beat,Verb,Plate,Echo,Master,Count};
    std::array<Chain,Count> chains;
    std::array<std::array<vocal::Delay,2>,5> delay;
    std::array<int,5> latencies{};
    std::array<float,3> send{},fxGain{};
    float micGain=1,beatGain=1,masterGain=1;
    juce::AudioBuffer<float> voice,beatWork,result;
    std::array<juce::AudioBuffer<float>,3> returns;
    juce::MidiBuffer midi;
    std::atomic<bool> checked{false};
    int phaseDelay=0,masterLatency=0,maximum=0;
    bool run(Bus,juce::AudioBuffer<float>&,int count);
};
