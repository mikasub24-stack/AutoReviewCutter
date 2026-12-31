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
    bool sendState(int,const void*,std::size_t);   // false while the previous one is still waiting (there is room for one)
    bool stateBusy() const;
    unsigned id() const noexcept{return identity;}
    bool exportBusy() const;
    juce::File projectFile() const;
    // The rack as it is now: every insert in chain order per bus. Ids 0..19 are the project's own slots; the user's plug-ins get 20+.
    struct InsertRow {int id=0,bus=0;bool bypass=false,broken=false,editable=false,legacy=false;juce::String name;};
    std::vector<InsertRow> inserts() const;
    unsigned insertsVersion() const noexcept;     // changes whenever the rack changed
    // One command at a time, answered by the project host a moment later (adding a plug-in can take a few seconds).
    bool commandBusy() const;
    bool addInsert(int bus,int position,const juce::String& descriptionXml);   // position -1 = at the end
    bool removeInsert(int id);
    bool bypassInsert(int id,bool on);
    bool moveInsert(int id,int position);
    // Valid once commandBusy() is false: the new id (add) or 0 (others) on success, below 0 on failure; -2 while still busy.
    int commandResult(juce::String& error) const;
    juce::Result sendSongKey(int,bool);
    std::atomic<float> micPeak{0},fxPeak{0},mixPeak{0},beatPeak{0},verbPeak{0},platePeak{0},echoPeak{0};
private:
    bool sendCommand(int kind,int a,int b,const void* data,std::size_t size);
    unsigned identity=0;
    struct Impl;
    std::unique_ptr<Impl> impl;
    std::atomic<bool> live{false};
};
int runProjectHost(const juce::String&);
