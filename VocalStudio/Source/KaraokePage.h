#pragma once
#include "MainComponent.h"
#include "StudioCards.h"
#include "YouTubeBrowser.h"
#include "RackView.h"
class KaraokePage final : public juce::Component,private juce::Timer {
public:
    explicit KaraokePage(StudioMain&);
    ~KaraokePage() override;
    void resized() override;
    void paint(juce::Graphics&) override;
    void pauseMusic(){browser.pause();}
    void probe(bool chooseV4){
        if(chooseV4)selectV4.onClick();
        browser.runAudioProbe();
    }
    float capturedPeak() const{return browser.capturedPeak();}
    std::uint64_t captured() const{return browser.capturedFrames();}
private:
    StudioMain& owner;YouTubeBrowser browser;
    juce::TextButton roomToggle,resetRoom,showDetails;
    bool roomVisible=false,detailsVisible=false;
    struct RoomControl {
        juce::Label label;
        juce::Slider slider;
        std::array<double,2> defaults{};
        std::array<std::atomic<float>*,2> targets{};
        juce::String property;
        double scale=1;
    };
    std::array<RoomControl,11> room;
    // Saved independently for V3 and V4.
    struct ToneControl {
        juce::Label label;
        juce::Slider slider;
        std::atomic<float>* target=nullptr;
        juce::String property;
        double scale=1;
    };
    std::array<ToneControl,7> tone;
    juce::Label toneTitle;
    juce::TextButton proVoice,toneReset,formantSwitch,live2024Button,installLive2024Button,referencePlugins,openAntares;
    // Declared before the window so the window is gone first.
    std::unique_ptr<RackController> rack;
    std::unique_ptr<RackWindow> rackWindow;
    juce::TextButton openRack;
    void showRack();
    std::unique_ptr<ProjectHost> pendingProject;
    NoticeCard projectState;
    juce::TextButton projectDetails,cancelProject;
    SlotCards projectCards;
    juce::Viewport projectList;
    double projectFraction=0;
    juce::ProgressBar projectProgress{projectFraction};
    bool expandedProject=false;
    void projectNotice(const juce::String&,const juce::String&,bool failure=false);
    void updateProject();
    void cancelLoad();
    std::unique_ptr<juce::FileChooser> live2024Chooser;
    juce::String live2024Report;
    juce::File live2024LocalFile;
    bool live2024Installed=false,loadingLive2024=false,hasLive2024Slots=false;
    bool canSwitchLive2024();
    void useInstalledLive2024();
    void installLive2024();
    void rememberLive2024(bool);
    void chooseVocalStyle(bool);
    void applyProVoice();
    juce::Label liveSignal,levelLabel;
    juce::int64 previousFrames=0;
    juce::TextButton selectV3,selectV4;
    bool useV4=false;
    void selectStyle(bool);
    void updateRoomTitle();
    juce::ToggleButton followSections;
    bool wasAd=false;
    juce::TextEditor search;
    juce::TextButton open,back,home,down,up,reset,takes,devices,antares,loadPlugin,mic,record,fixTune,redetectTone,refreshLatency;
    juce::Label title,offset,key,musicLabel,micLabel,antaresState,monitorLabel;
    juce::TextEditor status;
    juce::Viewport sidebar;juce::Component controls;
    juce::ComboBox input;
    juce::AudioPluginInstance* lastPlugin=nullptr;
    bool lastReference=false,lastReferenceSlider=false;
    juce::Slider music,micGain,monitorVocal;
    juce::ComboBox keySelect,scaleSelect;
    juce::ToggleButton autoKey;
    vocal::LiveToneLock toneLock;
    bool forceToneSend=true;int lastKey=-2;bool lastMinor=false;
    void change(int);void timerCallback() override;void sendKey();
};
