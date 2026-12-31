#pragma once
#include <juce_audio_utils/juce_audio_utils.h>
#include <array>
#include <atomic>
#include <functional>
#include <memory>
#include <vector>
#include "ProjectHost.h"
#include "PluginTone.h"

// The microphone, copied from the audio thread for the open plug-in windows: one writer, one reader, no locks.
struct MicTap {
    static constexpr int size=1<<15;
    std::atomic<bool> wanted{false};
    void push(const float* mic,int n) noexcept;
    bool pull(float* out,int n) noexcept;       // exactly n samples, or nothing
    void keepOnly(int newest) noexcept;         // drops an old backlog
private:
    juce::AbstractFifo fifo{size};
    std::array<float,size> ring{};
};

// A plug-in's own window for one HÁT LIVE slot. The plug-ins that make the sound live in the project host process, where their
// windows crashed. Here a second instance of the same plug-in is created in the main process with the slot's current state, its
// window is shown like in any DAW, and what is changed in it is sent back to the live plug-in a moment after the last change.
// The second instance is fed a copy of the microphone, so that its pitch display and meters move, and it is given the same song
// key as the live one. Its audio output is thrown away.
// A plug-in that crashes in its window is hidden and left alone; nothing here ever destroys third-party code.
class SlotEditors final:private juce::Timer {
public:
    using Live=std::function<ProjectHost*()>;
    SlotEditors(juce::AudioPluginFormatManager& formats,MicTap& tap,Live live,Live parked,std::function<void(const juce::String&)> say);
    ~SlotEditors() override;
    // False only when nothing could be asked of the project host.
    bool open(ProjectHost& host,int slot,double rate,int block);
    // Closes (hides, never destroys) the window of a slot that was removed from the rack.
    void closeSlot(unsigned hostId,int slot);
    bool waitingForProject() const noexcept{return waiting.slot>=0;}
    // The song key that was just sent to the live rack; open windows show it too.
    void followKey(unsigned hostId,int tonic,bool minor);
    // Called after an edit made in a plug-in window was handed to the live plug-in.
    std::function<void(int)> edited;
private:
    struct Entry;
    struct Waiting {unsigned host=0;int slot=-1;double deadline=0,rate=48000;int block=480,keySerial=0;};
    void timerCallback() override;
    void build(ProjectHost& host,const Waiting& request,const juce::MemoryBlock& packed);
    void pump();
    void process(Entry&,const float* mic,int n);
    void applyKey(Entry&);
    void sync(Entry&);
    void retire(Entry&,const juce::String& why);
    ProjectHost* hostFor(unsigned id) const;
    void say(const juce::String& text) const{if(message)message(text);}
    juce::AudioPluginFormatManager& formats;
    MicTap& tap;
    Live live,parked;
    std::function<void(const juce::String&)> message;
    std::vector<std::unique_ptr<Entry>> entries;
    Waiting waiting;
    int ticks=0;
    unsigned keyHost=0;
    int keyTonic=-1,keySerial=0;
    bool keyMinor=false;
    std::vector<float> heard;
};
