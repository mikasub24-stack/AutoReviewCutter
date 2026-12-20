#pragma once
#include <juce_audio_utils/juce_audio_utils.h>
#include <functional>
#include <memory>
#include <vector>
#include "ProjectHost.h"

// A plug-in's own window for one HÁT LIVE slot. The plug-ins that make the sound live in the project host process, where their
// windows crashed. Here a second instance of the same plug-in is created in the main process with the slot's current state, its
// window is shown like in any DAW, and what is changed in it is sent back to the live plug-in a moment after the last change.
// A plug-in that crashes in its window is hidden and left alone; nothing here ever destroys third-party code.
class SlotEditors final:private juce::Timer {
public:
    using Live=std::function<ProjectHost*()>;
    SlotEditors(juce::AudioPluginFormatManager& formats,Live live,Live parked,std::function<void(const juce::String&)> say);
    ~SlotEditors() override;
    // False only when nothing could be asked of the project host.
    bool open(ProjectHost& host,int slot,double rate,int block);
    // Closes (hides, never destroys) the window of a slot that was removed from the rack.
    void closeSlot(unsigned hostId,int slot);
    bool waitingForProject() const noexcept{return waiting.slot>=0;}
    // Called after an edit made in a plug-in window was handed to the live plug-in.
    std::function<void(int)> edited;
private:
    struct Entry;
    struct Waiting {unsigned host=0;int slot=-1;double deadline=0,rate=48000;int block=480;};
    void timerCallback() override;
    void build(ProjectHost& host,int slot,const juce::MemoryBlock& packed,double rate,int block);
    void sync(Entry&);
    void retire(Entry&,const juce::String& why);
    ProjectHost* hostFor(unsigned id) const;
    void say(const juce::String& text) const{if(message)message(text);}
    juce::AudioPluginFormatManager& formats;
    Live live,parked;
    std::function<void(const juce::String&)> message;
    std::vector<std::unique_ptr<Entry>> entries;
    Waiting waiting;
    int ticks=0;
};
