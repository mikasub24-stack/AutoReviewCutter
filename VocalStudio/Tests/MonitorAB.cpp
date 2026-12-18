#include "Engine.h"
#include <iostream>
#include <cmath>

namespace {
// No audio device or microphone is opened. Feed mono PCM into the same
// callback and block size that monitor the user's voice during karaoke.
bool render(const juce::File& src,const juce::File& dst,bool plugins,bool bypass,float phonesDb,
            const juce::File& tuner,int tonic,bool minor,bool lowLatency){
    if(!src.existsAsFile()||dst.exists()||dst==src)return false;
    StudioEngine e;
    std::unique_ptr<juce::AudioFormatReader> reader(e.formats.createReaderFor(src));
    if(!reader||reader->numChannels!=1||reader->lengthInSamples<1||
        reader->sampleRate<8000||reader->sampleRate>96000||
        reader->lengthInSamples>reader->sampleRate*45.)return false;
    constexpr int block=256;
    const double rate=reader->sampleRate;
    e.prepareForTest(rate,block);e.selectPreset(5);
    if(plugins){
        const auto verified=e.loadVocalRack();
        std::cerr<<verified.toStdString()<<std::endl;
    }
    e.fxBypass=bypass;e.liveMode=true;e.monitor=true;e.monitorVocalDb.store(phonesDb);
    e.fastKaraokeMonitor=false;
    if(tuner != juce::File{}){
        if(!tuner.exists() || tonic<0 || tonic>11) return false;
        juce::OwnedArray<juce::PluginDescription> descriptions;
        for(auto* f:e.pluginFormats.getFormats())
            if(f && f->getName()=="VST3") f->findAllTypesForFile(descriptions,tuner.getFullPathName());
        for(auto* d:descriptions){
            if(!d || !d->manufacturerName.containsIgnoreCase("Antares") || !d->name.containsIgnoreCase("Auto-Tune")) continue;
            juce::String error;
            auto instance=e.pluginFormats.createPluginInstance(*d,rate,block,error);
            if(!instance){std::cerr<<error.toStdString()<<std::endl; continue;}
            const auto result=e.installPlugin(std::move(instance));
            if(result.failed()){std::cerr<<result.getErrorMessage().toStdString()<<std::endl;continue;}
            break;
        }
        if(!e.pluginInstance() || !e.isAntaresActive()) return false;
        e.scanToneLink();
        if(!e.toneLink.complete()){
            std::cerr<<e.toneLinkStatus.toStdString()<<std::endl;return false;
        }
        // Local probe state only. Check the same unknown->known transition as live.
        e.toneLink.enabled=true;
        if(e.setLiveSongKey(-1,false).failed() || !e.isWaitingForAntaresKey()) return false;
        const auto state=e.setLiveSongKey(tonic,minor);
        if(state.failed()){std::cerr<<state.getErrorMessage().toStdString()<<std::endl;return false;}
        if(e.isWaitingForAntaresKey() || e.isPluginBypassed()) return false;
        if(lowLatency){
            // Only use an explicitly published, human-readable latency choice.
            // Do not touch global configuration or guess a hidden parameter ID.
            juce::AudioProcessorParameter* chosen=nullptr;float want=0.f;int matches=0;
            for(auto* param:e.pluginInstance()->getParameters()){
                if(!param)continue;
                const auto name=param->getName(128).trim().toLowerCase();
                if(!name.contains("latency"))continue;
                const auto steps=param->getNumSteps();
                std::cout<<"latency_param="<<name.toStdString()<<" steps="<<steps
                         <<" current="<<param->getText(param->getValue(),64).toStdString()<<std::endl;
                // Text for the current normalized value is available for every JUCE parameter.
                for(int i=0;steps>=2&&steps<=8&&i<steps;++i){
                    const float value=static_cast<float>(i)/(steps-1);
                    const auto label=param->getText(value,64).trim().toLowerCase();
                    // Auto-Tune Pro 10.1 exports the explicit on/off latency removal control.
                    // Its meaning is verified separately by measured audio and reported samples.
                    const bool namedSwitch=(name=="low latency"||name=="use low latency"||name=="low latency mode"||name=="latency removal")
                        && (label=="on"||label=="enabled"||label=="yes"||label=="true");
                    if(namedSwitch||label=="low latency"){chosen=param;want=value;++matches;}
                }
            }
            if(matches!=1||!chosen){std::cerr<<"No unique host-visible low-latency choice"<<std::endl;return false;}
            chosen->setValueNotifyingHost(want);
            if(std::abs(chosen->getValue()-want)>0.015f) return false;
            // Allow the locally instantiated VST3 to consume its parameter queue before reading latency.
            juce::AudioBuffer<float> silence(2,block);juce::MidiBuffer midi;
            auto* v=e.pluginInstance();
            for(int i=0;i<16;++i){silence.clear();v->processBlock(silence,midi);}
            e.monitor=false;
            const auto latency=e.refreshAntaresLatency();
            e.monitor=true;
            if(latency.failed()){std::cerr<<latency.getErrorMessage().toStdString()<<std::endl;return false;}
        }
        std::cout<<"tuner="<<e.pluginName().toStdString()
                 <<" plugin_latency_samples="<<e.effectivePluginLatency()
                 <<" tonic="<<tonic<<" minor="<<minor<<std::endl;
    }
    auto stream=dst.createOutputStream();if(!stream)return false;
    juce::WavAudioFormat wav;
    std::unique_ptr<juce::AudioFormatWriter> output(wav.createWriterFor(stream.get(),rate,2,24,{},0));
    if(!output)return false;
    stream.release();
    juce::AudioBuffer<float> input(1,block),mon(2,block);
    const float* mic[]={input.getReadPointer(0)};
    bool finite=true;float maxAmp=0;
    const juce::int64 end=reader->lengthInSamples+static_cast<juce::int64>(rate*2.);
    for(juce::int64 offset=0;offset<end;offset+=block){
        input.clear();
        const int count=static_cast<int>(juce::jmin<juce::int64>(block,end-offset));
        if(offset<reader->lengthInSamples){
            const int read=static_cast<int>(juce::jmin<juce::int64>(count,reader->lengthInSamples-offset));
            if(!reader->read(&input,0,read,offset,true,false))return false;
        }
        e.audioDeviceIOCallbackWithContext(mic,1,mon.getArrayOfWritePointers(),2,count,{});
        for(int channel=0;channel<2;++channel)for(int i=0;i<count;++i){
            const float x=mon.getSample(channel,i);
            finite=finite&&std::isfinite(x);
            maxAmp=juce::jmax(maxAmp,std::abs(x));
        }
        if(!finite||maxAmp>1.f||!output->writeFromAudioSampleBuffer(mon,0,count))return false;
    }
    std::cout<<"monitor_peak="<<maxAmp<<" proq3="<<e.vendorColorEqActive()
             <<" fx="<<!bypass<<std::endl;
    return maxAmp>0;
}
}
int main(int argc,char** argv){
    if(argc<3){std::cerr<<"Input mono WAV, output WAV, optionally --plugins, --dry, --phone-db=N, or --tune-path=VST3 --key=0..11 [--minor]\n";return 2;}
    juce::ScopedJuceInitialiser_GUI gui;
    bool plugins=false,bypass=false,minor=false,lowLatency=false;float db=0;int tonic=-1;juce::File tuner;
    for(int n=3;n<argc;++n){
        const juce::String arg(argv[n]);
        if(arg=="--plugins")plugins=true;
        else if(arg=="--dry")bypass=true;
        else if(arg=="--minor")minor=true;
        else if(arg=="--try-low-latency")lowLatency=true;
        else if(arg.startsWith("--key=")){
            const auto key=arg.substring(6);
            if(key.isEmpty()||key.length()>2||!key.containsOnly("0123456789"))return 2;
            tonic=key.getIntValue();if(tonic>11)return 2;
        }
        else if(arg.startsWith("--tune-path="))
            tuner=juce::File::getCurrentWorkingDirectory().getChildFile(arg.substring(12));
        else if(arg.startsWith("--phone-db="))db=juce::jlimit(-6.f,6.f,arg.fromFirstOccurrenceOf("=",false,false).getFloatValue());
        else return 2;
    }
    return render(juce::File::getCurrentWorkingDirectory().getChildFile(argv[1]),
                  juce::File::getCurrentWorkingDirectory().getChildFile(argv[2]),plugins,bypass,db,tuner,tonic,minor,lowLatency)?0:1;
}
