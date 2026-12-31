#pragma once
#include "Live2024Preset.h"
#include "Dsp.h"
#include "LegacyLiveEffect.h"
#include "PluginTone.h"
#include <juce_audio_processors/juce_audio_processors.h>
#include <memory>
#include <functional>
#include <mutex>
#include <vector>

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
    std::atomic<float> micPeak{0.f},mixPeak{0.f},fxPeak{0.f},beatPeak{0.f},verbPeak{0.f},platePeak{0.f},echoPeak{0.f};
    // --- Editing the rack while it plays (project host UI thread only) ---
    static constexpr int maxSlots=31;     // ids 0..19 are the project's slots, the rest are plug-ins the user adds
    static constexpr int busTotal=6;      // MIC, BEAT, VERB, PLATE, DELAY, MASTER
    struct InsertInfo {int id=0,bus=0;bool bypass=false,broken=false,editable=false,legacy=false;juce::String name;};
    std::vector<InsertInfo> describe() const;
    // Builds a VST3 plug-in, prepares it and puts it in `bus` at `position` (-1 = end). The slow part runs without the lock; only the
    // moment of linking it in holds `structure`, which keeps the audio thread out. Returns the new id, or -1 with `error` filled.
    int addPlugin(const juce::PluginDescription&,juce::AudioPluginFormatManager&,int bus,int position,double rate,int block,
                  std::mutex& structure,juce::String& error);
    // A removed plug-in is released and then left alone for good (never destroyed): tearing third-party code down is where it crashes.
    bool removeInsert(int id,std::mutex& structure);
    bool moveInsert(int id,int position,std::mutex& structure);
    bool setBypass(int id,bool on);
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
        int slotNo=0;                      // id+1, for the trace and the window
        juce::AudioBuffer<float> keep;     // the block as it came in, to hand on unchanged when the plug-in crashes
        juce::Atomic<int> bypass{0};       // the user switched it off: the block goes through unchanged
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
        bool dead=false;                   // removed by the user
    };
    std::vector<Slot> slots;
    juce::MidiBuffer midi;
    juce::AudioPluginInstance* autoTune=nullptr;
    PluginToneLink songLink;
    float backingMix=1.f;
    float gainSmoothing=.004f;
    std::atomic<bool> checked{false};
    int phaseDelay=0,masterLatency=0,maximum=0;
    double rate=48000;
    void refreshLatency();
    int chainLatency(int bus) const;
    bool run(Bus,juce::AudioBuffer<float>&,int count);
};
