#pragma once
#include <juce_audio_utils/juce_audio_utils.h>
#include <juce_audio_processors/juce_audio_processors.h>
#include "Dsp.h"
#include "LiveLevel.h"
#include "OpenStudioRoom.h"
#include "VendorVocalRack.h"
#include "AutoEq.h"
#include "LiveMusic.h"
#include "Pitch.h"
#include "VoiceFit.h"
#include "VoiceTone.h"
#include "LiveFormant.h"
#include "ProjectHost.h"
#include "SlotEditors.h"
#include "PluginTone.h"
#include <atomic>
#include <functional>
#include <memory>
#include <vector>

struct StudioTrack {
    juce::File file,originalFile;
    double originalTrimIn=0,originalTrimOut=0;
    juce::String name;
    juce::AudioBuffer<float> audio;
    std::vector<float> peaks;
    double sourceRate=48000, start=0, trimIn=0, trimOut=0;
    bool vocal=false;
    std::atomic<float> gainDb{0}, pan{0};
    std::atomic<bool> mute{false}, solo{false};
    float leftGain=1,rightGain=1;
    double duration() const noexcept {return juce::jmax(0.0,trimOut-trimIn);}
};

class StudioEngine final : public juce::AudioIODeviceCallback {
public:
    StudioEngine();
    ~StudioEngine() override;
    juce::AudioDeviceManager devices;
    juce::AudioFormatManager formats;
    juce::AudioPluginFormatManager pluginFormats;
    juce::String openDevice(const juce::String& savedXml={});
    bool loadLiveLevel();
    // Set when the key has to be sent again although it did not change: a project was (re)loaded or its saved rack re-applied.
    std::atomic<bool> toneResend{false};
    bool activateProject(std::unique_ptr<ProjectHost>);
    ProjectHost::State pollProject(){return live2024Rack?live2024Rack->poll():ProjectHost::State{};}
    // park=true keeps the loaded plug-in process so the next HÁT LIVE press resumes at once instead of loading 20 plug-ins again.
    void disableLive2024(bool park=false);
    bool resumeParkedProject();
    void discardParkedProject(){parkedProject.reset();}
    bool hasParkedProject() const noexcept{return parkedProject!=nullptr;}
    juce::StringArray referenceSlots()const{return live2024Rack?live2024Rack->slotLabels():juce::StringArray{};}
    bool referenceSlotEditable(int i)const{return live2024Rack&&live2024Rack->slotEditable(i);}
    // The plug-in's own window for a HÁT LIVE slot, opened here on a second instance; edits go back into the live plug-in.
    bool showProjectSlot(int i);
    void closeProjectSlot(int i);
    // The running HÁT LIVE project (nullptr while none is active), and the callback that reports edits made in a plug-in window.
    ProjectHost* project() const noexcept{return live2024Active()?live2024Rack.get():nullptr;}
    std::function<void(int)> slotEdited;
    std::function<void(const juce::String&)> slotMessage;
    bool referenceFaulted() const noexcept{return referenceEnabled.load()&&!live2024Active();}
    bool live2024Active() const noexcept{return referenceEnabled.load()&&live2024Rack&&live2024Rack->ready();}
    std::atomic<bool> referenceEnabled{false};
    std::atomic<float> referenceBeatBalance{1.f},referenceVocalDb{0.f};
    void loadLiveInstalledColor();
    void updateInstalledAmbience();
    bool livePluginFound(vocal::VendorVocalRack::Slot slot) const noexcept { return liveColorRack.moduleFound(slot); }
    bool livePluginActive(vocal::VendorVocalRack::Slot slot) const noexcept { return liveColorRack.active(slot); }
    std::atomic<bool> liveVstReady{false};
    std::atomic<juce::int64> liveVstFrames{0};
    void prepareForTest(double sampleRate=48000,int blockSize=256);
    void withAudioStopped(const std::function<void()>& edit);
    juce::Result readTrack(const juce::File&,bool vocal,std::unique_ptr<StudioTrack>& result);
    void addTrack(std::unique_ptr<StudioTrack>);
    void removeTrack(int index);
    void replaceTrack(int,std::unique_ptr<StudioTrack>);
    void replaceTracks(std::vector<std::pair<int,std::unique_ptr<StudioTrack>>>);
    juce::Result analyseTrack(int,vocal::PitchAnalysis&,std::atomic<bool>&,std::atomic<float>&);
    juce::Result renderPitchTrack(int,const vocal::PitchOptions&,std::unique_ptr<StudioTrack>&,std::atomic<bool>&,std::atomic<float>&);
    juce::Result restoreOriginalTrack(int,std::unique_ptr<StudioTrack>&);
    const std::vector<std::unique_ptr<StudioTrack>>& getTracks() const noexcept {return tracks;}
    juce::Result play();
    juce::Result ensureSampleRate();
    void stop();
    void seek(double seconds);
    bool isPlaying() const noexcept {return playing.load();}
    bool isRecording() const noexcept {return recording.load();}
    bool hasUnfinishedTake() const noexcept {return writer!=nullptr;}
    double position() const noexcept {return static_cast<double>(positionFrames.load())/sampleRate.load();}
    double duration() const noexcept;
    double effectTailSeconds() const noexcept;
    juce::Result startRecording(const juce::File& directory);
    juce::Result finishRecording(juce::File& completed,double& startSeconds);
    juce::Result exportMix(const juce::File&,std::atomic<bool>& cancel,std::atomic<float>& progress,int vocalIndex=-1);
    juce::String loadVocalRack();
    bool vendorColorEqActive() const noexcept { return vendorRack.active(vocal::VendorVocalRack::ColorEq); }
    bool vendorCompressorActive() const noexcept { return vendorRack.active(vocal::VendorVocalRack::Compressor); }
    bool vendorDeEsserActive() const noexcept { return vendorRack.active(vocal::VendorVocalRack::DeEsser); }
    juce::Result installPlugin(std::unique_ptr<juce::AudioPluginInstance>);
    void removePlugin();
    std::shared_ptr<vocal::LiveMusic> liveMusic=std::make_shared<vocal::LiveMusic>();
    std::atomic<bool> liveFormantEnabled{false};
    std::atomic<int> liveFormantDelay{0};
    std::atomic<bool> liveMode{false},fastKaraokeMonitor{false};
    juce::String karaokeLatencySummary() const;
    juce::Result refreshAntaresLatency();
    juce::Result setLiveSongKey(int tonic,bool minor);
    juce::Result auditionOriginal(int);
    bool isEqListening() const noexcept{return eqListening.load();}
    vocal::EqSettings eqSettings() const;
    void applyEq(const vocal::EqSettings&);
    juce::Result analyseEqTrack(int,vocal::EqRecommendation&,std::atomic<bool>&,std::atomic<float>&);
    vocal::VoiceProfile voiceProfile;
    PluginToneLink toneLink;
    int songTonic=-1;bool songMinor=false;
    juce::String songKeySource,toneLinkStatus;
    bool isPluginBypassed() const noexcept {return pluginBypassed.load();}
    bool isAntaresActive() const;
    bool isWaitingForAntaresKey() const noexcept {return heldForUnknownKey.load();}
    juce::Result fixTuneArtifacts();
    juce::Result undoTuneArtifacts();
    void keepTuneChanges();
    bool canUndoTuneArtifacts() const noexcept{return !tuneUndo.empty();}
    juce::String tuneFixStatus;

    void setPluginBypassed(bool);
    juce::Result setSongKey(int tonic,bool minor,const juce::String& source);
    juce::Result sendSongKey();
    void scanToneLink();
    int effectivePluginLatency() const noexcept {
        const bool autoHold=liveMode.load()&&!eqListening.load()&&heldForUnknownKey.load();
        return (calibrationInputOnly.load()||(pluginBypassed.load()&&!autoHold))?0:pluginLatency.load();
    }
    juce::AudioPluginInstance* pluginInstance() const noexcept {return plugin.get();}
    juce::String pluginName() const {return plugin ? plugin->getName() : juce::String::fromUTF8("VST3: chưa chọn");}
    juce::StringArray inputNames() const;
    double rate() const noexcept {return sampleRate.load();}
    int blockSize() const noexcept {return currentBlock.load();}
    double latencyMs() const noexcept;
    juce::String deviceSummary(bool showLatency=true) const;
    void selectPreset(int index);
    // Independent live banks. A single selector is sampled once per audio callback.
    struct V3Room {
        explicit V3Room(const vocal::VocalParameters& p)
            : shortReverb(p.shortReverb), reverb(p.reverb), decaySeconds(p.decaySeconds),
              preDelayMs(p.preDelayMs), delay(p.delay), delayMs(p.delayMs), delayFeedback(p.delayFeedback),
              glue(p.glue), spread(p.spread), distance(p.distance), reverbDuck(p.reverbDuck) {}
        std::atomic<float> shortReverb,reverb,decaySeconds,preDelayMs,delay,delayMs,delayFeedback;
        std::atomic<float> glue,spread,distance,reverbDuck;
    } v3Room{vocal::livePreset(false)},v4Room{vocal::livePreset(true)};
    std::atomic<bool> useV4{false};
    // Live voice colour on the Hát screen; shared by V3 and V4, monitor path only.
    std::atomic<float> toneLow{0},toneBody{0},toneFront{0},toneClear{0},toneSmooth{0},toneSweet{0},toneDouble{0};
    void setKaraokeMode(bool enabled) noexcept {
        if(enabled) liveV3.store(true);
        liveMode.store(enabled);
        if(!enabled) liveV3.store(false);
    }
    vocal::VocalParameters liveParameters() const noexcept;
    void studioPolish();
    void setSessionDirectory(juce::File dir) {sessionDirectory=std::move(dir);}
    const juce::File& session() const noexcept {return sessionDirectory;}
    juce::Result saveProject(const juce::File&,const vocal::EqSettings* storedEq=nullptr);
    juce::Result loadProject(const juce::File&,bool importLiveSetup=false);
    static bool isAutoTune(const juce::PluginDescription& desc){
        const auto name=desc.name.toLowerCase().retainCharacters("abcdefghijklmnopqrstuvwxyz");
        return name.contains("autotune")&&desc.manufacturerName.containsIgnoreCase("antares");
    }
    void newProject();
    juce::var projectState(const vocal::EqSettings* storedEq=nullptr) const;
    void createDemo();

    std::atomic<bool> calibrationInputOnly{false};
    std::atomic<bool> monitor{false},fxBypass{false},latencyCompensation{true};
    std::atomic<int> inputChannel{0},recordingFault{0};
    std::atomic<float> inputDb{0},highPass{80},warmth{-2},presence{2},threshold{-18},ratio{3},makeup{2},deEss{.35f},reverb{.10f},delay{.04f},delayMs{240},masterDb{-3},manualOffsetMs{0};
    std::atomic<float> leveling{0},dynamicTame{0},reverbDuck{0},studioColor{0},noiseReduction{0};
    std::atomic<float> shortReverb{0}, monitorEffectsPeak{0};
    std::atomic<float> bodyLift{0},nasalCut{0},edgeCut{0},lofi{0};
    std::atomic<bool> openRoom{false},preparedEq{false};
    std::atomic<float> v3Color{0},ride{0};
    std::atomic<float> air{0},unmud{0},roomGlue{0},roomSpread{0},roomDistance{0};
    std::atomic<float> decaySeconds{1.2f},preDelayMs{20},damping{.65f},width{1},delayFeedback{.27f},deharsh{0};
    std::atomic<float> inputPeak{0},outputPeak{0},inputRms{0},gainReduction{0};
    std::atomic<float> monitorVocalDb{0},monitorVocalPeak{0}; // karaoke phones only
    std::atomic<bool> inputClipped{false},inputPresent{false};
    std::atomic<juce::int64> capturedFrames{0};
    juce::String lastDeviceError;
    void audioDeviceIOCallbackWithContext(const float* const*,int,float* const*,int,int,const juce::AudioIODeviceCallbackContext&) override;
    void audioDeviceAboutToStart(juce::AudioIODevice*) override;
    void audioDeviceStopped() override;
    void audioDeviceError(const juce::String&) override;
private:
    std::vector<PluginTuneChange> tuneUndo;
    void prepare(double,int);
    void resetProcessing();
    std::atomic<bool> liveV3{false};
    void processChunk(const float*,float* const*,int,int,bool,bool,const vocal::VocalParameters&,bool);
    vocal::VocalParameters parameters() const noexcept;
    std::vector<std::unique_ptr<StudioTrack>> tracks;
    std::unique_ptr<StudioTrack> eqAudition;
    std::atomic<bool> eqListening{false};
    std::atomic<double> sampleRate{48000},pluginTailSeconds{0};
    std::atomic<int> pluginInputs{2},pluginOutputs{2};
    std::atomic<int> currentBlock{256},driverInputLatency{0},driverOutputLatency{0},pluginLatency{0};
    std::atomic<juce::int64> positionFrames{0};
    std::atomic<bool> playing{false},recording{false},pluginBypassed{false};
    juce::TimeSliceThread diskThread{"Vocal recording writer"};
    std::unique_ptr<juce::AudioFormatWriter::ThreadedWriter> writer;
    std::atomic<juce::AudioFormatWriter::ThreadedWriter*> activeWriter{nullptr};
    std::unique_ptr<juce::AudioPluginInstance> plugin;
    juce::AudioBuffer<float> vocalBus,musicBus,monoInput,alignedDry,roomInput,roomSmall,roomPlate;
    juce::MidiBuffer midi;
    // Dedicated live state. A prior Studio take cannot seed a reverb or compressor tail.
    std::unique_ptr<juce::AudioPluginInstance> liveSlot;
    juce::MidiBuffer levelMidi;
    vocal::LiveLevel liveFallback;
    vocal::VoiceTone liveTone;
    vocal::LiveFormant liveFormant;
    std::unique_ptr<ProjectHost> live2024Rack;
    std::unique_ptr<ProjectHost> parkedProject;
    MicTap micTap;
    std::unique_ptr<SlotEditors> slotEditors;
    bool liveFormantWas=false;
    vocal::VocalChain v3RoomFx;
    vocal::VoiceRide liveRider;
    vocal::Limiter liveLimiter;
    vocal::VoiceRide rider;
    vocal::V3DirectLevel v3DirectLevel;
    vocal::VocalChain playbackFx,monitorFx,vocalAmbience;
    vocal::OpenStudioRoom space;
    vocal::VendorVocalRack vendorRack,liveColorRack;
    juce::AudioBuffer<float> liveEchoBus;
    std::array<float,4> lastLiveAmbience{-1.f,-1.f,-1.f,-1.f};
    std::array<float,3> liveReturnGain{};
    float spaceShortGain=0,spaceLongGain=0,spaceEnv=0,spaceGlue=0,spaceSpread=0,spaceDistance=0;
    std::array<vocal::Biquad,2> spaceWetMud;
    vocal::Limiter limiter;
    vocal::NoiseExpander micNoise,playbackNoise;
    vocal::LiveTuneBlend liveTuneBlend;
    bool liveTuneWasActive=false;
    int clipHoldSamples=0; // audio thread only (or while callback is detached)
    std::array<vocal::Delay,2> musicDelay;
    juce::File sessionDirectory,recordFile;
    double recordStart=0;
    float currentMaster=1,currentMonitorVocalGain=1,smoothing=.001f;
    bool callbackAttached=false,offline=false,testMode=false;
    std::atomic<bool> heldForUnknownKey{false};
    std::atomic<bool> suspending{false};
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(StudioEngine)
};
