#pragma once
#include "MainComponent.h"
#include "YouTubeBrowser.h"
class KaraokePage final : public juce::Component,private juce::Timer {
public:
    explicit KaraokePage(StudioMain&);
    ~KaraokePage() override;
    void resized() override;
    void paint(juce::Graphics&) override;
    void leave();
    void pauseMusic(){browser.pause();}
    void probe(){browser.runAudioProbe();}
    float capturedPeak() const{return browser.capturedPeak();}
    std::uint64_t captured() const{return browser.capturedFrames();}
private:
    StudioMain& owner;YouTubeBrowser browser;
    juce::TextButton roomToggle,resetRoom,showDetails;
    bool roomVisible=false,detailsVisible=false;
    struct RoomControl {
        juce::Label label;
        juce::Slider slider;
        double initial=0;
    };
    std::array<RoomControl,11> room;
    juce::Label v3Label,liveSignal,rackResult;
    juce::String lastRackResult;
    juce::ToggleButton followSections;
    bool wasAd=false;
    juce::TextEditor search;
    juce::TextButton open,back,home,down,up,reset,advanced,devices,antares,loadPlugin,mic,record,fixTune,redetectTone,refreshLatency,loadRack;
    juce::Label title,offset,key,musicLabel,micLabel,noiseLabel,antaresState,monitorLabel;
    juce::TextEditor status;
    juce::Viewport sidebar;juce::Component controls;
    juce::ComboBox input;
    juce::AudioPluginInstance* lastPlugin=nullptr;
    juce::Slider music,micGain,noise,monitorVocal;
    juce::ComboBox keySelect,scaleSelect;
    juce::ToggleButton autoKey,fastMonitor;
    vocal::LiveToneLock toneLock;
    bool forceToneSend=true;int lastKey=-2;bool lastMinor=false;
    void change(int);void timerCallback() override;void sendKey();
};
