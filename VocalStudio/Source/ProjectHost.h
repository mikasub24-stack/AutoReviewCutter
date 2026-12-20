#pragma once
#include "Live2024Rack.h"

// The main process never creates an insert from the CPR. Only the child owns
// the native plug-ins, their windows and the project processing thread.
class ProjectHost {
public:
    ProjectHost();
    ~ProjectHost();
    struct State {
        bool loading=false,active=false;
        int done=0;
        juce::String title,detail,tone;
    };
    bool start(const juce::File&,double,int,int fixture=0);
    State poll();
    bool ready() const noexcept{return live.load();}
    void prepare(double,int);
    void reset();
    void render(const float*,bool,float,float,const juce::AudioBuffer<float>&,float* const*,int,int);
    int delaySamples() const noexcept;
    juce::StringArray slotLabels() const;
    bool slotEditable(int) const;
    bool show(int);
    // Asks the project host for the plug-in identity and state of one slot; pollState returns 0 while waiting, 1 when `packed` holds
    // [uint32 length][description XML][state bytes], -1 when it cannot be had. sendState puts an edited state back into the live plug-in.
    bool requestState(int);
    int pollState(juce::MemoryBlock& packed);
    bool sendState(int,const void*,std::size_t);
    unsigned id() const noexcept{return identity;}
    juce::Result sendSongKey(int,bool);
    std::atomic<float> micPeak{0},fxPeak{0},mixPeak{0};
private:
    unsigned identity=0;
    struct Impl;
    std::unique_ptr<Impl> impl;
    std::atomic<bool> live{false};
};
int runProjectHost(const juce::String&);
