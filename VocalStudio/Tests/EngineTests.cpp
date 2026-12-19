#include "Engine.h"
#include "MonoPlugin.h"
#include <stdexcept>
namespace {void check(bool condition,const juce::String& message){if(!condition)throw std::runtime_error(message.toStdString());}}
int runStudioSelfTests(const juce::String& commandLine){
    const auto args=juce::StringArray::fromTokens(commandLine,true);const auto argument=[&](const char* name){const int i=args.indexOf(name);return i>=0&&i+1<args.size()?args[i+1].unquoted():juce::String{};};
    const auto output=argument("--report");const auto directory=juce::File::getSpecialLocation(juce::File::tempDirectory).getNonexistentChildFile("VocalStudio-SelfTest",{},false);directory.createDirectory();juce::StringArray passed;juce::String failure;
    try {StudioEngine engine;engine.prepareForTest();engine.setSessionDirectory(directory);engine.fxBypass.store(true);engine.masterDb.store(0);engine.latencyCompensation.store(false);
        // Exercise the actual shipped VST3, including mixed block lengths,
        // the two monitor profiles and the independent fallback path.
        {
            auto host=std::make_unique<StudioEngine>();
            auto reference=std::make_unique<StudioEngine>();
            check(host->loadLiveLevel(),"load LiveFX/VocalStudio Live Level.vst3");
            for(auto* unit:{host.get(),reference.get()}){
                unit->prepareForTest(48000,256);
                unit->setKaraokeMode(true);unit->monitor=true;
                unit->fxBypass=true;unit->noiseReduction=1;
            }
            juce::AudioBuffer<float> input(1,256),output(2,256),expected(2,256);
            const float* microphone[]={input.getReadPointer(0)};
            int count=0;
            double diff=0,voice=0,stereo=0,tail=0;
            for(int block=0;block<400;++block){
                host->useV4=block>=180;reference->useV4=block>=180;
                const int size=block%3==0?113:256;
                for(int i=0;i<size;++i){
                    const float a=block<60?.008f:(block<306?.084f:0.f);
                    input.setSample(0,i,a*float(std::sin(2*vocal::pi*(count+i)*221/48000.)));
                }
                host->audioDeviceIOCallbackWithContext(microphone,1,output.getArrayOfWritePointers(),2,size,{});
                reference->audioDeviceIOCallbackWithContext(microphone,1,expected.getArrayOfWritePointers(),2,size,{});
                count+=size;
                for(int i=0;i<size;++i){
                    const float l=output.getSample(0,i),r=output.getSample(1,i);
                    const float dl=l-expected.getSample(0,i),dr=r-expected.getSample(1,i);
                    diff+=dl*dl+dr*dr;voice+=l*l+r*r;
                    if(block>210&&block<300)stereo+=(l-r)*(l-r);
                    if(block>340)tail+=l*l+r*r;
                }
            }
            check(host->liveVstReady.load()&&host->liveVstFrames.load()==count,"monitor skipped installed VST3");
            check(voice>1&&diff<voice*.00001&&stereo>.001&&tail>.001,"VST3/software monitor, singing and stereo release");
            host->setKaraokeMode(false);
            host->audioDeviceIOCallbackWithContext(microphone,1,output.getArrayOfWritePointers(),2,256,{});
            check(host->liveVstFrames.load()==count,"monitor VST processed Studio audio");
            passed.add("Live Level VST3 in V3/V4 monitor, stereo under sustained notes and tail, fallback matched, Studio isolated");
        }
        // Test the same live device callback used by karaoke, with no playback
        // track and without assuming an external plugin is installed.
        {
            StudioEngine live;live.prepareForTest();live.liveMode=true;live.monitor=true;
            live.masterDb=0;live.fxBypass=true;live.openRoom=true;
            live.v3Color=0;live.ride=0;live.reverb=0;live.delay=0;
            juce::AudioBuffer<float> micBlock(1,256),monitorBlock(2,256);
            const float* microphone[]={micBlock.getReadPointer(0)};
            auto probe=[&](bool karaoke){
                live.setKaraokeMode(karaoke);
                live.prepareForTest();
                double voice=0,tail=0,difference=0;
                for(int blockIndex=0;blockIndex<110;++blockIndex){
                    for(int i=0;i<256;++i){const int sample=blockIndex*256+i;
                        micBlock.setSample(0,i,blockIndex<42?.15f*std::sin(2*vocal::pi*220*sample/48000.):0.f);
                    }
                    live.audioDeviceIOCallbackWithContext(microphone,1,monitorBlock.getArrayOfWritePointers(),2,256,{});
                    for(int i=0;i<256;++i){const float l=monitorBlock.getSample(0,i),r=monitorBlock.getSample(1,i);
                        check(std::isfinite(l)&&std::isfinite(r)&&std::abs(l)<1,"finite bounded live output");
                        if(blockIndex>=25&&blockIndex<41)voice+=l*l;
                        if(blockIndex>=52&&blockIndex<84){tail+=l*l+r*r;difference+=(l-r)*(l-r);}
                    }
                }
                return std::array<double,3>{voice,tail,difference};
            };
            const auto on=probe(true),off=probe(false);
            live.v3Room.shortReverb=0;live.v3Room.reverb=0;live.v3Room.delay=0;
            const auto noRoom=probe(true);
            check(noRoom[1]<1e-8 && noRoom[0]>.01 && std::abs(noRoom[0]-off[0])>1.e-4,
                  "turning down all rooms keeps V3 vocal processing on the mic");
            check(live.fxBypass.load()&&live.openRoom.load()&&live.v3Color.load()==0,
                  "live V3 never rewrites the Studio mix");
            check(on[0]>.01&&off[0]>.01&&on[1]>1e-6&&on[2]>1e-8&&off[1]<1e-10,
                  "karaoke preset processes the actual monitor and has a stereo tail with FX on only");
            passed.add("V3 Live overrides old bypass, produces stereo mic returns and keeps its color with the returns muted");
        }
        {
            const auto imported=argument("--legacy-profile");
            const auto fixture=imported.isEmpty()?directory.getChildFile("LiveLegacy.vocalstudio"):juce::File(imported);
            if(imported.isEmpty()){
                auto legacy=engine.projectState();
                auto* fx=legacy["fx"].getDynamicObject();
                fx->setProperty("karaokeDefaultInitialized",true);fx->setProperty("bypass",true);
                fx->setProperty("noiseReduction",1.0);fx->setProperty("inputDb",-3.5);
                fx->setProperty("highPass",175);fx->setProperty("warmth",6);fx->setProperty("lofi",1);
                fx->setProperty("reverb",.4);fx->setProperty("delay",.3);fx->setProperty("decaySeconds",4);
                legacy.getDynamicObject()->setProperty("masterDb",-24);
                check(fixture.replaceWithText(juce::JSON::toString(legacy)),"write old FX fixture");
            }
            const auto untouched=fixture.loadFileAsString();
            auto live=std::make_unique<StudioEngine>();
            live->prepareForTest();live->setSessionDirectory(directory);live->setKaraokeMode(true);
            auto render=[&]{
                live->prepareForTest(48000,256);live->monitor=true;
                std::vector<float> samples;
                juce::AudioBuffer<float> in(1,256),out(2,256);
                const float* mic[]={in.getReadPointer(0)};
                for(int k=0;k<168;++k){
                    for(int j=0;j<256;++j){
                        const auto n=256*k+j;
                        const double t=n/48000.;
                        const double db=k<18?.003:(k<60?.076:(k<88?.018:0.));
                        in.setSample(0,j,float(db*(std::sin(2*vocal::pi*201*t)+.36*std::sin(2*vocal::pi*402*t))));
                    }
                    live->audioDeviceIOCallbackWithContext(mic,1,out.getArrayOfWritePointers(),2,256,{});
                    for(int j=0;j<256;++j)for(int c=0;c<2;++c){
                        const auto v=out.getSample(c,j);check(std::isfinite(v),"finite callback");
                        samples.push_back(v);
                    }
                }
                return samples;
            };
            live->newProject();live->inputDb=-3.5f;
            const auto clean=render();
            live->useV4=true;
            const auto four=render();
            check(four!=clean,"live selection reaches the monitor");
            live->useV4=false;
            check(live->loadProject(fixture,true).wasOk(),"migrate previous settings");
            check(live->inputDb.load()==-3.5f && live->session()==directory && live->noiseReduction.load()==0.f
                  && !live->fxBypass.load() && live->getTracks().empty(),"migrate trim only into new V3 session");
            check(render()==clean,"migrated and clean callback differ");
            check(live->loadProject(fixture).wasOk() && live->fxBypass.load() && live->noiseReduction.load()==1.f
                  && live->reverb.load()>.39f && live->masterDb.load()<-20.f,"extreme legacy profile actually loaded");
            check(render()==clean,"full legacy project leaks through live bypass");
            live->fxBypass=false;live->openRoom=true;live->studioColor=1;live->preparedEq=true;
            live->masterDb=6;live->noiseReduction=1;live->lofi=1;live->v3Color=0;live->ride=0;
            check(render()==clean,"legacy FX, master, noise or room leaked into V3");
            live->v3Room.shortReverb=0;live->v3Room.reverb=0;live->v3Room.delay=0;
            const auto dryOnly=render();
            live->v3Room.delay=.12f;
            const auto echoOnly=render();
            live->v3Room.delay=0;live->v3Room.reverb=.26f;
            const auto roomOnly=render();
            live->v3Room.decaySeconds=.4f;
            const auto shorter=render();
            double voice=0,reverbEnergy=0,echoEnergy=0,shortEnergy=0;
            for(size_t i=0;i<clean.size();++i){
                if(i<2*240)check(dryOnly[i]==clean[i]&&roomOnly[i]==clean[i]&&echoOnly[i]==clean[i],
                                    "return controls changed the leading direct sample");
                if(i<2*15000)voice+=dryOnly[i]*dryOnly[i];
                if(i>2*25000){
                    reverbEnergy+=roomOnly[i]*roomOnly[i];echoEnergy+=echoOnly[i]*echoOnly[i];
                    shortEnergy+=shorter[i]*shorter[i];
                    check(std::abs(dryOnly[i])<1.e-5f,"unrequested hidden tail");
                }
            }
            check(voice>.01 && echoEnergy>1.e-6 && reverbEnergy>shortEnergy*1.05 && shortEnergy>1.e-8,"independent echo, room and decay");
            live->useV4=true;
            check(render()==four,"V3 edits or old Studio settings leaked into V4");
            live->v4Room.shortReverb=0;live->v4Room.reverb=0;live->v4Room.delay=0;
            const auto dryFour=render();
            check(dryFour!=dryOnly && dryFour!=four,"V4 dry and room are independent");
            live->v4Room.delay=.12f;
            const auto echoFour=render();
            live->v4Room.delay=0;live->v4Room.reverb=.25f;
            const auto roomFour=render();
            check(roomFour!=echoFour && roomFour!=dryFour && echoFour!=dryFour,"V4 independent echo and room");
            for(size_t i=0;i<2*240;++i)
                check(dryFour[i]==four[i] && dryFour[i]==roomFour[i] && dryFour[i]==echoFour[i],"V4 dry onset");
            live->useV4=false;
            check(render()==shorter,"V4 settings did not stay in their own bank");
            passed.add("V4 mic A/B: distinct dry, independent wet returns, identical clean and legacy V4, V3 restored");
            check(fixture.loadFileAsString()==untouched,"old session was modified");
            passed.add("V3 mic A/B: identical 86016 stereo sample values on clean, migrated and extreme legacy FX profiles; wet-only echo and reverb");
        }
        auto started=engine.startRecording(directory);check(started.wasOk(),"start recording: "+started.getErrorMessage());constexpr int block=256,blocks=20;juce::AudioBuffer<float> input(1,block),out(2,block);for(int n=0;n<blocks;++n){for(int i=0;i<block;++i)input.setSample(0,i,.125f*std::sin(static_cast<float>((n*block+i)*.04)));const float* source[]={input.getReadPointer(0)};engine.audioDeviceIOCallbackWithContext(source,1,out.getArrayOfWritePointers(),2,block,{});}
        juce::File take;double position=0;auto finished=engine.finishRecording(take,position);check(finished.wasOk(),"finish recording: "+finished.getErrorMessage());std::unique_ptr<juce::AudioFormatReader> raw(engine.formats.createReaderFor(take));check(raw!=nullptr&&raw->lengthInSamples==block*blocks&&raw->bitsPerSample==24&&raw->numChannels==1,"24-bit dry WAV sample count");juce::AudioBuffer<float> dry(1,block*blocks);check(raw->read(&dry,0,dry.getNumSamples(),0,true,false),"read dry file");for(int i=0;i<dry.getNumSamples();++i)check(std::abs(dry.getSample(0,i)-.125f*std::sin(static_cast<float>(i*.04)))<.000001,"raw recording must remain unprocessed");raw.reset();passed.add("dry recording: exact frames, mono 24-bit and unchanged input");
        std::unique_ptr<StudioTrack> track;check(engine.readTrack(take,true,track).wasOk(),"import recorded track");track->start=0;engine.addTrack(std::move(track));const auto project=directory.getChildFile("Test.vocalstudio");check(engine.saveProject(project).wasOk(),"save project");check(engine.loadProject(project).wasOk(),"reload project");check(engine.getTracks().size()==1,"track state reload");passed.add("atomic project save and state reload");
        {
            auto v3Project=directory.getChildFile("V3.vocalstudio");
            // Imitate an existing project already initialized by 1.5.9-10, saved with FX off.
            auto old=engine.projectState();
            old["fx"].getDynamicObject()->setProperty("karaokeDefaultInitialized",true);
            const auto oldProject=directory.getChildFile("OldLive.vocalstudio");
            check(oldProject.replaceWithText(juce::JSON::toString(old))&&engine.loadProject(oldProject).wasOk(),"open older live mix");
            engine.inputDb=-3.5f;engine.setKaraokeMode(true);
            const auto initial=engine.liveParameters();
            check(!initial.bypass && initial.inputDb==-3.5f && initial.v3Color==.8f && initial.ride==.8f
                  && initial.reverb==.18f && initial.decaySeconds==1.65f && initial.delay==.025f,
                  "V3 defaults ignore the prior bypass and keep microphone gain");
            engine.v3Room.decaySeconds=2.35f;engine.v3Room.reverb=.21f;engine.v3Room.delay=.04f;
            engine.setKaraokeMode(false);
            check(engine.fxBypass.load()&&engine.v3Color.load()==0,"old Studio mix remains unchanged");
            engine.setKaraokeMode(true);
            const auto adjusted=engine.liveParameters();
            check(adjusted.v3Color==.8f&&adjusted.reverb==.21f&&adjusted.delay==.04f&&adjusted.decaySeconds==2.35f,
                  "room changes survive reentry and preserve V3 color");
            engine.setKaraokeMode(false);
            engine.selectPreset(5);engine.reverb=.215f;
            engine.v3Color=.68f;
            check(engine.saveProject(v3Project).wasOk(),"save V3 state");
            engine.v3Color=0;engine.ride=0;
            check(engine.loadProject(v3Project).wasOk()&&std::abs(engine.v3Color.load()-.68f)<.0001f&&std::abs(engine.ride.load()-.8f)<.0001f,"load V3 state");
            check(std::abs(engine.reverb.load()-.215f)<.0001f && engine.liveParameters().reverb==.21f,
                  "studio and live room settings remain independent");
            check(engine.loadProject(project).wasOk()&&engine.v3Color.load()==0&&engine.ride.load()==0,"restore neutral project");
            passed.add("V3 on legacy sessions, independent live reverb controls, input trim and Studio round trip");
        }
        {const auto count=engine.getTracks().size();engine.liveMode=true;engine.monitor=true;engine.getTracks()[0]->mute=true;check(engine.auditionOriginal(0).wasOk(),"audition raw microphone in live YouTube mode");juce::AudioBuffer<float> auditionOut(2,256),unwantedMic(1,256);for(int i=0;i<256;++i)unwantedMic.setSample(0,i,.5f);const float* mic[]={unwantedMic.getReadPointer(0)};for(int b=0;b<8;++b){engine.audioDeviceIOCallbackWithContext(mic,1,auditionOut.getArrayOfWritePointers(),2,256,{});for(int i=0;i<256;++i){const int n=b*256+i;if(n>=100)check(std::abs(auditionOut.getSample(0,i)-dry.getSample(0,n-48)*.70710678f)<.00002,"A/B audition must hear only original mic file, not live mic or timeline mute/solo");}}engine.stop();engine.seek(0);engine.liveMode=false;engine.monitor=false;engine.getTracks()[0]->mute=false;check(!engine.isEqListening()&&engine.getTracks().size()==count,"audition must not add, remove or overwrite source tracks");passed.add("A/B auditions original microphone alone, suppresses live input and preserves project tracks");}{const auto accepted=engine.eqSettings();auto preview=accepted;preview.highPass=60;preview.presence=-2;engine.applyEq(preview);check(engine.saveProject(project,&accepted).wasOk(),"save accepted EQ while B is only a preview");check(vocal::sameEq(engine.eqSettings(),preview),"autosave must not interrupt live EQ preview");check(engine.loadProject(project).wasOk()&&vocal::sameEq(engine.eqSettings(),accepted),"unaccepted preview must not become project EQ on reload");engine.applyEq(preview);check(engine.saveProject(project).wasOk()&&engine.loadProject(project).wasOk()&&vocal::sameEq(engine.eqSettings(),preview),"accepted EQ persists in project");engine.applyEq(accepted);check(engine.saveProject(project).wasOk(),"restore original project EQ");passed.add("EQ A/B autosave keeps accepted settings without changing live preview; accepted EQ round-trips");}
        {std::atomic<bool> cancelled{false};std::atomic<float> renderProgress{0};vocal::PitchAnalysis analysis;check(engine.analyseTrack(0,analysis,cancelled,renderProgress).wasOk()&&analysis.medianHz>250&&analysis.medianHz<350,"native engine pitch analysis");vocal::PitchOptions options;options.semitones=2;std::unique_ptr<StudioTrack> rendered;check(engine.renderPitchTrack(0,options,rendered,cancelled,renderProgress).wasOk()&&rendered,"native pitch render");check(rendered->audio.getNumSamples()==dry.getNumSamples()&&rendered->originalFile==take&&rendered->file!=take,"pitch render preserves duration and original path");engine.replaceTrack(0,std::move(rendered));check(engine.saveProject(project).wasOk()&&engine.loadProject(project).wasOk(),"save and reload pitch source history");check(engine.exportMix(take,cancelled,renderProgress,0).failed(),"processed vocal cannot overwrite its historical original WAV");std::unique_ptr<StudioTrack> original;check(engine.restoreOriginalTrack(0,original).wasOk()&&original->file==take,"restore original source after project reload");engine.replaceTrack(0,std::move(original));check(engine.saveProject(project).wasOk(),"save restored project");passed.add("native pitch analysis, render, exact duration and original restoration after project reload");}
        {std::unique_ptr<StudioTrack> backing;check(engine.readTrack(take,false,backing).wasOk(),"load competing backing for vocal stem export");backing->gainDb=12;backing->solo=true;engine.addTrack(std::move(backing));engine.getTracks()[0]->mute=true;engine.liveMode=true;std::atomic<bool> stemCancel{false};std::atomic<float> stemProgress{0};const auto stem=directory.getChildFile("VocalOnly.wav");check(engine.exportMix(stem,stemCancel,stemProgress,0).wasOk(),"export vocal independently of music, mute, solo and live mode");std::unique_ptr<juce::AudioFormatReader> stemReader(engine.formats.createReaderFor(stem));juce::AudioBuffer<float> stemAudio(2,dry.getNumSamples());check(stemReader&&stemReader->bitsPerSample==24&&stemReader->numChannels==2&&stemReader->read(&stemAudio,0,dry.getNumSamples(),0,true,true),"vocal stem is stereo PCM24");for(int i=100;i<dry.getNumSamples()-100;++i)check(std::abs(stemAudio.getSample(0,i)-dry.getSample(0,i)*.70710678f)<.00001,"vocal stem must not contain backing or change raw-source timing");check(engine.getTracks().size()==2&&engine.getTracks()[0]->mute&&engine.getTracks()[1]->solo&&!engine.isEqListening()&&!engine.isPlaying(),"stem export must restore transport and preserve track states");const auto keep=directory.getChildFile("KeepVocal.wav");keep.replaceWithText("keep existing");stemCancel=true;check(engine.exportMix(keep,stemCancel,stemProgress,0).failed()&&keep.loadFileAsString()=="keep existing"&&!engine.isEqListening(),"cancelled vocal export preserves prior destination and clears audition mode");stemCancel=false;check(engine.exportMix(take,stemCancel,stemProgress,0).failed(),"vocal render cannot overwrite raw source");engine.liveMode=false;engine.getTracks()[0]->mute=false;engine.removeTrack(1);passed.add("vocal-only PCM24 export excludes backing, preserves source/track states and handles cancellation");
            const auto previousEq=engine.eqSettings();auto eq=previousEq;eq.highPass=63;eq.presence=-1.25f;eq.inputDb=1;engine.applyEq(eq);engine.studioPolish();check(vocal::sameEq(engine.eqSettings(),eq)&&engine.leveling>.6f&&engine.dynamicTame>.5f&&engine.reverbDuck>.6f&&!engine.fxBypass,"studio polish preserves personal EQ and enables vocal processing");check(engine.saveProject(project).wasOk()&&engine.loadProject(project).wasOk()&&engine.leveling>.6f&&engine.dynamicTame>.5f&&engine.reverbDuck>.6f,"new vocal processors round-trip in saved project");auto legacy=engine.projectState();auto* fx=legacy["fx"].getDynamicObject();fx->removeProperty("leveling");fx->removeProperty("dynamicTame");fx->removeProperty("reverbDuck");const auto legacyFile=directory.getChildFile("LegacyFX.vocalstudio");legacyFile.replaceWithText(juce::JSON::toString(legacy));check(engine.loadProject(legacyFile).wasOk()&&engine.leveling==0&&engine.dynamicTame==0&&engine.reverbDuck==0,"old projects retain old processing until user enables new stages");engine.selectPreset(0);engine.fxBypass=true;engine.applyEq(previousEq);check(engine.saveProject(project).wasOk(),"restore original test project FX");passed.add("studio preset preserves personal EQ; new processors persist and old projects remain compatible");}
        const auto interrupted=directory.getChildFile("Interrupted.recording.wav");juce::MemoryBlock damaged;check(take.loadFileAsData(damaged),"read recovery fixture");auto* bytes=static_cast<unsigned char*>(damaged.getData());for(int i=4;i<8;++i)bytes[i]=0;
        bool foundData=false;for(std::size_t i=12;i+8<damaged.getSize();){const auto size=static_cast<juce::uint32>(bytes[i+4])|(static_cast<juce::uint32>(bytes[i+5])<<8)|(static_cast<juce::uint32>(bytes[i+6])<<16)|(static_cast<juce::uint32>(bytes[i+7])<<24);if(bytes[i]=='d'&&bytes[i+1]=='a'&&bytes[i+2]=='t'&&bytes[i+3]=='a'){for(int j=4;j<8;++j)bytes[i+j]=0;foundData=true;break;}i+=8+size+(size&1);}
        check(foundData&&interrupted.replaceWithData(damaged.getData(),damaged.getSize()),"write stale WAV header fixture");auto recoveryState=engine.projectState();recoveryState.getDynamicObject()->setProperty("recoveringTake",interrupted.getFullPathName());recoveryState.getDynamicObject()->setProperty("recoveringStart",.25);const auto recoveryProject=directory.getChildFile("Recovery.vocalstudio");check(recoveryProject.replaceWithText(juce::JSON::toString(recoveryState)),"write recovery project");
        {StudioEngine recovery;recovery.prepareForTest();check(recovery.loadProject(recoveryProject).wasOk(),"recover interrupted take with stale RIFF lengths");check(recovery.getTracks().size()==2,"recovered take appended");const auto& restored=*recovery.getTracks()[1];check(restored.audio.getNumSamples()==dry.getNumSamples()&&restored.start==.25,"recovered frames and timeline position");for(int i=0;i<dry.getNumSamples();++i)check(std::abs(restored.audio.getSample(0,i)-dry.getSample(0,i))<.000001,"recovered samples unchanged");}
        {auto calibrationState=recoveryState;calibrationState.getDynamicObject()->setProperty("recoveringCalibration",true);const auto calibrationProject=directory.getChildFile("CalibrationRecovery.vocalstudio");check(calibrationProject.replaceWithText(juce::JSON::toString(calibrationState)),"write interrupted calibration recovery project");StudioEngine recoveredCalibration;recoveredCalibration.prepareForTest();check(recoveredCalibration.loadProject(calibrationProject).wasOk()&&recoveredCalibration.getTracks().size()==2&&recoveredCalibration.getTracks()[1]->mute.load(),"recovered voice calibration must not play as part of the song");calibrationState.getDynamicObject()->setProperty("recoveringCalibration",false);passed.add("interrupted voice calibration recovers muted and does not contaminate song playback");}
        juce::MemoryBlock untouched;check(interrupted.loadFileAsData(untouched)&&untouched==damaged,"recovery preserves interrupted original");passed.add("crash recovery from stale WAV headers preserves samples and original file");
        const auto finalized=interrupted.getSiblingFile("Interrupted.wav");check(take.copyFileTo(finalized)&&interrupted.deleteFile(),"simulate finalized take before project save");{StudioEngine recovery;recovery.prepareForTest();check(recovery.loadProject(recoveryProject).wasOk()&&recovery.getTracks().size()==2,"recover finalized take after interrupted project update");check(recovery.getTracks()[1]->file==finalized,"reuse finalized take without rewriting");}passed.add("recover finalized take when interrupted before project update");
        std::atomic<bool> cancel{false};std::atomic<float> progress{0};const auto mix=directory.getChildFile("Mix.wav");check(engine.exportMix(mix,cancel,progress).wasOk(),"export mix");std::unique_ptr<juce::AudioFormatReader> reader(engine.formats.createReaderFor(mix));check(reader&&reader->bitsPerSample==24&&reader->numChannels==2,"stereo 24-bit export");juce::AudioBuffer<float> first(2,block*blocks);check(reader->read(&first,0,first.getNumSamples(),0,true,true),"read export");for(int i=100;i<first.getNumSamples()-100;++i)check(std::abs(first.getSample(0,i)-dry.getSample(0,i)*.70710678f)<.00001,"export alignment: compensate limiter latency");reader.reset();passed.add("offline WAV export and sample-aligned limiter compensation");
        engine.fxBypass=false;engine.reverb=0;engine.delay=.3f;engine.delayMs=800;engine.delayFeedback=.65f;engine.threshold=0;engine.ratio=1;engine.makeup=0;const auto tailMix=directory.getChildFile("LongEcho.wav");check(engine.exportMix(tailMix,cancel,progress).wasOk(),"export extended echo tail");{std::unique_ptr<juce::AudioFormatReader> tail(engine.formats.createReaderFor(tailMix));juce::AudioBuffer<float> late(2,4096);check(tail&&tail->lengthInSamples>48000*10&&tail->read(&late,0,4096,static_cast<juce::int64>(48000*4.8),true,true),"extended tail length and read");check(late.getMagnitude(0,4096)>.00001f,"late echo beyond three seconds must remain in mix");}engine.selectPreset(0);engine.fxBypass=true;passed.add("extended delay/reverb export tail preserves audible late echoes");
        const auto preserved=directory.getChildFile("Preserve.wav");preserved.replaceWithText("existing data");cancel.store(true);check(engine.exportMix(preserved,cancel,progress).failed(),"export cancellation");check(preserved.loadFileAsString()=="existing data","cancel must preserve destination");cancel.store(false);passed.add("cancel-safe output without replacing existing file");
        {
            auto waitFor=[](ProjectHost& child){
                ProjectHost::State state;
                for(int step=0;step<600;++step){
                    state=child.poll();
                    if(!state.loading)break;
                    juce::Thread::sleep(20);
                }
                return state;
            };
            const auto fake=directory.getChildFile("fixture.cpr");
            ProjectHost failed;
            check(failed.start(fake,48000,256,1),"start isolated project crash fixture");
            const auto report=waitFor(failed);
            check(!report.loading&&!report.active&&report.done==1&&report.detail.contains("FabFilter Pro-Q 3")
                  &&report.detail.contains("ArtsAcousticReverb")&&report.detail.contains("0x47"),
                  "process exit survives, preserves completed slot, name and exit code: "+report.detail);
            passed.add("Isolated PJ exit after slot one preserves progress and failed slot, main app survives");
            ProjectHost normal;
            check(normal.start(fake,48000,256,2),"restart project after abrupt exit");
            const auto loaded=waitFor(normal);
            check(loaded.active&&loaded.done==20,"project worker ready");
            juce::AudioBuffer<float> beat(2,256),out(2,256);
            float source[256]{};
            for(int i=0;i<256;++i){source[i]=.25f;beat.setSample(0,i,.2f);beat.setSample(1,i,-.2f);}
            for(int k=0;k<6;++k){
                out.clear();
                normal.render(source,true,.8f,.5f,beat,out.getArrayOfWritePointers(),2,256);
                juce::Thread::sleep(30);
            }
            check(std::abs(out.getSample(0,100)-.3f)<.00001f&&std::abs(out.getSample(1,100)-.1f)<.00001f,
                  "separate IPC mic and stereo music");
            passed.add("PJ retry after worker exit, 20 progress markers and stereo audio transport");
        }
        if(const auto file=argument("--room-fixture");file.isNotEmpty()){
            const std::array<std::uint8_t,4> bank{0,0,2,0};
            auto room=LegacyLiveEffect::open(juce::File(file),{0x54657374,bank},48000,256);
            check(room&&room->latency()==512,"load isolated Win32 room");
            juce::AudioBuffer<float> block(2,256);
            for(int k=0;k<6;++k){
                for(int i=0;i<256;++i){block.setSample(0,i,.8f);block.setSample(1,i,-.6f);}
                room->process(block,256);
                if(k>=2)check(std::abs(block.getSample(0,255)-.4f)<1.e-6f&&std::abs(block.getSample(1,255)+.3f)<1.e-6f,"32-bit stereo return");
                juce::Thread::sleep(35);
            }
            passed.add("Win32 room worker, bank recall and audio round trip");
        }
        if(const auto file=argument("--legacy-fixture");file.isNotEmpty()){
            const std::array<std::uint8_t,4> state{0,0,2,0};
            auto legacy=LegacyLiveEffect::open(juce::File(file),{0x54657374,state},48000,256);
            check(legacy&&legacy->inputs()==2&&legacy->outputs()==2&&legacy->latency()==0,"open exact legacy effect and restore bank");
            check(!LegacyLiveEffect::open(juce::File(file),{0x54657375,state},48000,256),"refuse a different legacy effect ID");
            juce::AudioBuffer<float> x(2,256);
            for(int i=0;i<256;++i){x.setSample(0,i,.8f);x.setSample(1,i,-.6f);}
            legacy->process(x,256);
            check(std::abs(x.getSample(0,255)-.4f)<1.e-6f&&std::abs(x.getSample(1,255)+.3f)<1.e-6f,
                  "restored bank processed a stereo block");
            legacy->reset();check(legacy->prepare(44100,128),"legacy sample rate and buffer change");
            passed.add("open, restore and render an actual legacy stereo effect DLL");
        }
        const auto fixture=argument("--fixture");if(fixture.isNotEmpty()){juce::OwnedArray<juce::PluginDescription> descriptions;for(int i=0;i<engine.pluginFormats.getNumFormats();++i)engine.pluginFormats.getFormat(i)->findAllTypesForFile(descriptions,fixture);check(!descriptions.isEmpty(),"discover real VST3 fixture");juce::String error;auto plugin=engine.pluginFormats.createPluginInstance(*descriptions[0],48000,256,error);check(plugin!=nullptr,"instantiate VST3: "+error);check(engine.installPlugin(std::move(plugin)).wasOk(),"install VST3");auto parameter=[&](const juce::String& name)->juce::AudioPluginInstance::HostedParameter*{for(int i=0;i<engine.pluginInstance()->getParameters().size();++i){auto* p=engine.pluginInstance()->getHostedParameter(i);if(p&&p->getName(128)==name)return p;}return nullptr;};check(engine.toneLink.complete(),"discover exact Key/Scale labels without assuming enum order");
            check(engine.fixTuneArtifacts().failed(),"fix requires a confirmed song key");
            check(engine.setSongKey(2,false,"fix fixture shifted D major").wasOk(),"set shifted song key before fix");
            engine.setPluginBypassed(true);check(engine.fixTuneArtifacts().failed()&&engine.isPluginBypassed(),"fix preserves explicit bypass");engine.setPluginBypassed(false);
            auto snapshotOther=[&]{std::vector<float> vals;for(auto* param:engine.pluginInstance()->getParameters())
                if(param->getName(128)!="Key"&&param->getName(128)!="Scale")vals.push_back(param->getValue());return vals;};
            const auto beforeFix=snapshotOther();
            parameter("Key")->setValueNotifyingHost(0.0f);
            parameter("Scale")->setValueNotifyingHost(.5f);
            check(engine.fixTuneArtifacts().wasOk(),"send only confirmed Key/Scale");
            check(std::abs(parameter("Key")->getValue()-5.0f/11.0f)<.0001f
                  &&parameter("Key")->getCurrentValueAsText()=="D"
                  &&parameter("Scale")->getCurrentValueAsText()=="Major",
                  "correct a manually drifted plugin key and scale");
            check(snapshotOther()==beforeFix&&!engine.canUndoTuneArtifacts(),"no other VST3 setting changes when fixing tone");
            check(engine.saveProject(project).wasOk()&&engine.loadProject(project).wasOk(),"persist tone with installed VST3 state");
            check(engine.songTonic==2&&!engine.songMinor&&snapshotOther()==beforeFix,"stored tone and other settings survive reopening");
            {auto damaged=juce::JSON::parse(project);check(damaged["plugin"].isObject(),"saved VST3 state exists");
            damaged["plugin"].getDynamicObject()->setProperty("state","invalid encoded state");
            auto badFile=project.getSiblingFile("InvalidVSTState.vocalstudio");
            check(badFile.replaceWithText(juce::JSON::toString(damaged)),"write malformed state fixture");
            auto* current=engine.pluginInstance();
            check(engine.loadProject(badFile).failed()&&engine.pluginInstance()==current,"malformed Antares state must not replace open session");}
            check(engine.play().wasOk(),"transport for send guard");check(engine.fixTuneArtifacts().failed(),"studio send cannot interrupt playing transport");engine.stop();
            passed.add("Fix tone restores only Key/Scale and preserves all other VST3 controls and project state");
            const int keyOrder[]={3,4,5,6,7,8,9,10,11,0,1,2};for(int note=0;note<12;++note){check(engine.setSongKey(note,(note%2)!=0,"fixture beat key").wasOk(),"send and confirm Key/Scale");auto* root=parameter("Key");auto* scale=parameter("Scale");check(root&&scale&&!root->isAutomatable()&&!scale->isAutomatable()&&std::abs(root->getValue()-keyOrder[note]/11.0f)<.0001f,"public non-automatable controls accept stopped-transport Key changes in actual plugin order");check(std::abs(scale->getValue()-((note%2)? .5f:1.0f))<.0001f,"Major/Minor mapped using plugin labels");}check(engine.setSongKey(-1,false,"unclear new song").failed()&&engine.isPluginBypassed()&&engine.songTonic==-1,"unknown song key must bypass tuning instead of reusing prior key");check(engine.setSongKey(11,true,"new confirmed song key").wasOk()&&!engine.isPluginBypassed(),"confirmed key resumes only automatic hold bypass");engine.setPluginBypassed(true);check(engine.setSongKey(0,false,"manual bypass preserved").wasOk()&&engine.isPluginBypassed(),"new key must preserve user's explicit bypass");engine.setPluginBypassed(false);check(engine.setSongKey(11,true,"fixture beat key").wasOk(),"restore expected key after bypass test");passed.add("unknown key never reuses prior song tuning; valid key resumes auto hold and preserves manual bypass");// Verify controller changes reach the actual VST3 audio processor while recording.
            auto* liveProbe=parameter("Live Probe");check(liveProbe!=nullptr,"live probe parameter");liveProbe->setValueNotifyingHost(1);engine.liveMode=true;engine.monitor=true;engine.fxBypass=true;engine.masterDb=0;check(engine.startRecording(directory).wasOk(),"start uninterrupted live key recording");juce::AudioBuffer<float> liveInput(1,256),liveOut(2,256);for(int i=0;i<256;++i)liveInput.setSample(0,i,.1f);const float* liveSource[]={liveInput.getReadPointer(0)};int liveBlocks=0;
            // Eight 256-sample blocks cover the 25 ms live fade, fixture delay, and limiter. Still require every raw frame.
            for(int note=0;note<12;++note){check(engine.setLiveSongKey(note,note%2).wasOk(),"live Key/Scale controller update");for(int j=0;j<8;++j){engine.audioDeviceIOCallbackWithContext(liveSource,1,liveOut.getArrayOfWritePointers(),2,256,{});++liveBlocks;}const float expected=.070710678f*static_cast<float>((keyOrder[note]+1)/32.0+(note%2?1:2)/128.0);check(std::abs(liveOut.getSample(0,255)-expected)<.00002f,"live Key/Scale must reach DSP without transport restart");check(engine.isRecording()&&engine.capturedFrames.load()==liveBlocks*256,"live key changes must not interrupt raw recording");}
            const float unboosted=liveOut.getSample(0,255);
            engine.monitorVocalDb.store(6.0f);
            for(int j=0;j<36;++j){engine.audioDeviceIOCallbackWithContext(liveSource,1,liveOut.getArrayOfWritePointers(),2,256,{});++liveBlocks;}
            check(std::abs(liveOut.getSample(0,255)-unboosted*vocal::dbToGain(6.f))<.0001f,
                  "phones fader boosts the live post-VST3 vocal by 6 dB");
            check(engine.isRecording()&&engine.capturedFrames.load()==liveBlocks*256,"changing phones fader does not interrupt recording");
            engine.monitorVocalDb.store(0.0f);
            check(engine.setLiveSongKey(-1,false).wasOk()&&engine.isPluginBypassed(),"live new song holds old key bypass");check(engine.setLiveSongKey(11,true).wasOk()&&!engine.isPluginBypassed(),"live confirmed key resumes automatic bypass");juce::File liveTake;double liveStart=0;check(engine.finishRecording(liveTake,liveStart).wasOk(),"finish live key recording");{std::unique_ptr<juce::AudioFormatReader> rawLive(engine.formats.createReaderFor(liveTake));check(rawLive&&rawLive->lengthInSamples==liveBlocks*256,"all live recorded frames preserved");
            juce::AudioBuffer<float> sample(1,1);
            check(rawLive->read(&sample,0,1,rawLive->lengthInSamples-1,true,false)
                &&std::abs(sample.getSample(0,0)-.1f)<.000002f,"monitor boost does not change the recorded raw WAV");}check(liveTake!=take,"consecutive takes within one second must have different final files");{std::unique_ptr<juce::AudioFormatReader> firstTake(engine.formats.createReaderFor(take));juce::AudioBuffer<float> preservedDry(1,dry.getNumSamples());check(firstTake&&firstTake->lengthInSamples==dry.getNumSamples()&&firstTake->read(&preservedDry,0,dry.getNumSamples(),0,true,false),"first take retained after rapid consecutive recording");for(int i=0;i<dry.getNumSamples();++i)check(std::abs(preservedDry.getSample(0,i)-dry.getSample(0,i))<.000001,"new recording must never replace previous raw take");}engine.stop();engine.liveMode=false;engine.monitor=false;liveProbe->setValueNotifyingHost(0);passed.add("live 12-key VST3 processor changes preserve uninterrupted dry microphone recording");
            {
                const auto previousReverb=engine.reverb.load(),previousDelay=engine.delay.load(),previousColor=engine.studioColor.load(),previousDuck=engine.reverbDuck.load();
                auto measureTail=[&](bool bypass,bool useNewRoom=false){
                    engine.liveMode=true;engine.monitor=true;engine.openRoom=useNewRoom;engine.reverb=.34f;engine.delay=0;
                    engine.studioColor=0;engine.reverbDuck=.3f;engine.fxBypass=bypass;engine.prepareForTest();
                    double tail=0;
                    for(int j=0;j<105;++j){
                        for(int i=0;i<256;++i)liveInput.setSample(0,i,j<47?.25f*std::sin(2*vocal::pi*220*(j*256+i)/48000.):0.f);
                        engine.audioDeviceIOCallbackWithContext(liveSource,1,liveOut.getArrayOfWritePointers(),2,256,{});
                        if(j>=60&&j<85)for(int i=0;i<256;++i){const auto v=liveOut.getSample(0,i);tail+=v*v;}
                    }
                    return tail;
                };
                const double withRoom=measureTail(false),withoutRoom=measureTail(true);
                check(withRoom>1e-5&&withoutRoom<1e-10,"karaoke headphones must carry real reverb tail when FX is enabled, and none when bypassed");
                const double newRoom=measureTail(false,true),newBypass=measureTail(true,true);
                check(newRoom>1e-5&&newBypass<1e-10,"new studio send stays audible in live output after the input is silent");
                engine.openRoom=false;
                engine.liveMode=false;engine.monitor=false;engine.fxBypass=true;engine.reverb=previousReverb;engine.delay=previousDelay;engine.studioColor=previousColor;engine.reverbDuck=previousDuck;engine.prepareForTest();
            }
            passed.add("karaoke live monitor returns audible room tail with FX on and removes it when bypassed");
            auto goodLink=engine.toneLink;engine.toneLink.notes[1]=engine.toneLink.notes[0];const float rootBefore=parameter("Key")->getValue();check(engine.sendSongKey().failed()&&parameter("Key")->getValue()==rootBefore,"incomplete/ambiguous mapping must not modify plugin");engine.toneLink=goodLink;vocal::PitchOptions doubleCorrection;doubleCorrection.correction=.5f;std::unique_ptr<StudioTrack> blocked;check(engine.renderPitchTrack(0,doubleCorrection,blocked,cancel,progress).failed(),"prevent double correction when external tuner active");const bool originalMute=engine.getTracks()[0]->mute.load();engine.calibrationInputOnly=true;engine.monitor=true;engine.fxBypass=false;check(engine.play().wasOk(),"start calibration monitor test");juce::AudioBuffer<float> calibrationInput(1,256),calibrationOut(2,256);for(int i=0;i<256;++i)calibrationInput.setSample(0,i,.1f);const float* calibrationPointers[]={calibrationInput.getReadPointer(0)};engine.audioDeviceIOCallbackWithContext(calibrationPointers,1,calibrationOut.getArrayOfWritePointers(),2,256,{});for(int i=100;i<256;++i)check(std::abs(calibrationOut.getSample(0,i)-.070710678f)<.00001,"calibration hears raw mic without backing, FX or external tune");engine.stop();engine.calibrationInputOnly=false;engine.monitor=false;engine.fxBypass=true;check(engine.getTracks()[0]->mute.load()==originalMute,"calibration must not alter saved track mute state");passed.add("voice calibration bypasses backing and tuning without modifying project mutes");engine.voiceProfile={true,45,65,55,2.5};passed.add("real VST3 Key/Scale automation, all notes, nonstandard enum order, mapping guard and double-tune prevention");check(engine.saveProject(project).wasOk()&&engine.loadProject(project).wasOk(),"restore VST3 state");check(engine.pluginInstance()!=nullptr,"VST3 restored");check(engine.toneLink.complete()&&engine.songTonic==11&&engine.songMinor&&engine.voiceProfile.valid&&engine.voiceProfile.lowMidi==45,"restore plugin mapping, song key and personal voice range");engine.setPluginBypassed(true);const auto bypassFile=directory.getChildFile("PluginBypass.wav");check(engine.exportMix(bypassFile,cancel,progress).wasOk(),"host plugin bypass export");{std::unique_ptr<juce::AudioFormatReader> bypassReader(engine.formats.createReaderFor(bypassFile));juce::AudioBuffer<float> bypassData(2,block*blocks);check(bypassReader&&bypassReader->read(&bypassData,0,bypassData.getNumSamples(),0,true,true),"read bypass mix");for(int i=200;i<bypassData.getNumSamples()-100;++i)check(std::abs(bypassData.getSample(0,i)-dry.getSample(0,i)*.70710678f)<.00001,"plugin bypass must remove effect and its latency");}engine.setPluginBypassed(false);passed.add("plugin bypass keeps dry gain and sample alignment; saved personal range and mapping restored");const auto processed=directory.getChildFile("VST3Mix.wav");check(engine.exportMix(processed,cancel,progress).wasOk(),"export VST3 mix");std::unique_ptr<juce::AudioFormatReader> vst(engine.formats.createReaderFor(processed));juce::AudioBuffer<float> data(2,block*blocks);check(vst&&vst->read(&data,0,data.getNumSamples(),0,true,true),"read plugin mix");for(int i=200;i<data.getNumSamples()-100;++i)check(std::abs(data.getSample(0,i)-dry.getSample(0,i)*.35355339f)<.00001,"VST3 latency compensation and processing");passed.add("real VST3 loading, project state, processing and latency compensation");check(engine.installPlugin(std::make_unique<MonoPluginFixture>()).wasOk(),"host must negotiate mono-only vocal plugin");std::vector<PluginTuneChange> unsupported;juce::String unsupportedReport;check(applyNaturalTuning(*engine.pluginInstance(),unsupported,unsupportedReport).failed()&&unsupported.empty(),"unsupported plugin does not guess normalized tuning parameters");passed.add("Fix Auto-Tune refuses unsupported plugin controls");check(engine.pluginInstance()->getTotalNumInputChannels()==1&&engine.pluginInstance()->getTotalNumOutputChannels()==1,"mono bus survives prepare");const auto monoFile=directory.getChildFile("MonoPluginMix.wav");check(engine.exportMix(monoFile,cancel,progress).wasOk(),"export mono-only plugin");{std::unique_ptr<juce::AudioFormatReader> monoReader(engine.formats.createReaderFor(monoFile));juce::AudioBuffer<float> monoData(2,block*blocks);check(monoReader&&monoReader->read(&monoData,0,monoData.getNumSamples(),0,true,true),"read mono plugin mix");for(int i=200;i<monoData.getNumSamples()-100;++i)check(std::abs(monoData.getSample(0,i)-dry.getSample(0,i)*.35355339f)<.00001&&std::abs(monoData.getSample(0,i)-monoData.getSample(1,i))<.00001,"mono plugin gain and both output channels preserved");}passed.add("mono-only vocal plugin negotiation and stereo output routing");}
    } catch(const std::exception& e){failure=e.what();}
    auto* report=new juce::DynamicObject();report->setProperty("passed",failure.isEmpty());report->setProperty("checks",passed);report->setProperty("error",failure);report->setProperty("files",directory.getFullPathName());if(output.isNotEmpty()){const juce::File file(output);file.getParentDirectory().createDirectory();file.replaceWithText(juce::JSON::toString(juce::var(report),true));}else {juce::Logger::writeToLog(juce::JSON::toString(juce::var(report),true));}
    return failure.isEmpty()?0:1;
}
