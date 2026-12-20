#pragma once
#include "Live2024Preset.h"
#include "Dsp.h"
#include "LegacyLiveEffect.h"
#include "PluginTone.h"
#include <juce_audio_processors/juce_audio_processors.h>
#include <memory>
#include <functional>

class Live2024Rack {
public:
    static std::unique_ptr<Live2024Rack> load(const live2024::Profile&,juce::AudioPluginFormatManager&,
                                            double rate,int block,juce::String& report,const std::function<void(int,int,int)>& progress);
    ~Live2024Rack();
    void prepare(double rate,int block);
    void reset();
    juce::Result sendSongKey(int note,bool minor);
    juce::StringArray slotLabels() const;
    bool slotEditable(int) const;
    // One slot's plug-in identity and state, packed as [uint32 length][description XML][state bytes], so the main process can open
    // the plug-in's own window on a second instance, and the edited state can be put back. Both calls are guarded.
    bool exportSlot(int,juce::MemoryBlock&);
    bool importSlot(int,const void*,std::size_t);
    std::unique_ptr<juce::Component> slotEditor(int);
    bool ready() const noexcept {return checked;}
    int delaySamples() const noexcept {return phaseDelay+masterLatency;}
    void render(const float* mic,bool monitoring,float phoneGain,float balance,const juce::AudioBuffer<float>& beat,
                float* const* outputs,int channels,int frames);
    std::atomic<float> micPeak{0.f},mixPeak{0.f},fxPeak{0.f};
    // Bit i-1 is set once slot i crashed while processing and was bypassed.
    unsigned brokenSlots() const noexcept {return brokenMask.load();}
private:
    std::atomic<unsigned> brokenMask{0};
    struct Insert {
        std::unique_ptr<juce::AudioPluginInstance> plugin;
        std::unique_ptr<LegacyLiveEffect> legacy;
        int in=2,out=2;
        bool broken=false;                 // the plug-in crashed or gave up while processing: it is skipped from now on and never touched again
        bool strict=false;                 // while a plug-in is being tested at load, bad output is a failure; live, the block is passed on unchanged
        int badBlocks=0;
        int slotNo=0;                      // 1..20, for the trace and the window
        juce::AudioBuffer<float> keep;     // the block as it came in, to hand on unchanged when the plug-in crashes
        void release(){if(plugin)plugin->releaseResources();if(legacy)legacy->release();}
        void reset(){if(plugin)plugin->reset();if(legacy)legacy->reset();}
        bool process(juce::AudioBuffer<float>&,int,juce::MidiBuffer&);
        bool prepare(double,int);
        int latency() const{return plugin?plugin->getLatencySamples():legacy->latency();}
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
    struct Slot {
        juce::String label;
        juce::AudioPluginInstance* modern=nullptr;
        LegacyLiveEffect* legacy=nullptr;
    };
    std::vector<Slot> slots;
    juce::MidiBuffer midi;
    juce::AudioPluginInstance* autoTune=nullptr;
    PluginToneLink songLink;
    float backingMix=1.f;
    float gainSmoothing=.004f;
    std::atomic<bool> checked{false};
    int phaseDelay=0,masterLatency=0,maximum=0;
    bool run(Bus,juce::AudioBuffer<float>&,int count);
};
