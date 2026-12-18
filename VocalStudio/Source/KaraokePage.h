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
    juce::TextButton v3Preset,showDetails;
    bool detailsVisible=false;
    juce::Label v3Label,rideLabel,liveSignal,rackResult;
    juce::String lastRackResult;
    juce::Slider v3Color,ride;
    juce::ToggleButton followSections;
    bool wasAd=false;
    juce::TextEditor search;
    juce::TextButton open,back,home,down,up,reset,advanced,devices,fx,antares,loadPlugin,mic,record,softReverb,clearReverb,fxEnable,autoEq,polish,fixTune,redetectTone,refreshLatency,loadRack;
    juce::Label title,offset,key,musicLabel,micLabel,reverbLabel,delayLabel,noiseLabel,antaresState,monitorLabel,fxTitle,colorLabel,smoothLabel,tailLabel,shortRoomLabel,returnsLabel,bodyLabel,nasalLabel,edgeLabel,lofiLabel,essLabel,compLabel,compReading,airLabel,unmudLabel,glueLabel,spreadLabel,distanceLabel;
    juce::TextEditor status;
    juce::Viewport sidebar;juce::Component controls;
    juce::ComboBox input;
    juce::AudioPluginInstance* lastPlugin=nullptr;
    juce::Slider music,micGain,reverb,delay,noise,monitorVocal,color,smooth,tail,shortRoom,body,nasal,edge,lofi,ess,comp,air,unmud,glue,spread,distance;
    juce::ComboBox keySelect,scaleSelect;
    juce::ToggleButton autoKey,fastMonitor,modernRoom,eqReady;
    vocal::LiveToneLock toneLock;
    bool forceToneSend=true;int lastKey=-2;bool lastMinor=false;
    void change(int);void timerCallback() override;void sendKey();
};
