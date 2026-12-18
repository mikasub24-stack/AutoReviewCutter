#include "Engine.h"
#include <iostream>
#include <cmath>

namespace {
// No audio device or microphone is opened. Feed mono PCM into the same
// callback and block size that monitor the user's voice during karaoke.
bool render(const juce::File& src,const juce::File& dst,bool plugins,bool bypass,float phonesDb){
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
    auto stream=dst.createOutputStream();if(!stream)return false;
    juce::WavAudioFormat wav;
    std::unique_ptr<juce::AudioFormatWriter> output(wav.createWriterFor(stream.get(),rate,2,24,{},0));
    if(!output)return false;
    stream.release();
    e.fxBypass=bypass;e.liveMode=true;e.monitor=true;e.monitorVocalDb.store(phonesDb);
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
    if(argc<3){std::cerr<<"Input mono WAV, output WAV, optionally --plugins, --dry or --phone-db=N\n";return 2;}
    juce::ScopedJuceInitialiser_GUI gui;
    bool plugins=false,bypass=false;float db=0;
    for(int n=3;n<argc;++n){
        const juce::String arg(argv[n]);
        if(arg=="--plugins")plugins=true;
        else if(arg=="--dry")bypass=true;
        else if(arg.startsWith("--phone-db="))db=juce::jlimit(-6.f,6.f,arg.fromFirstOccurrenceOf("=",false,false).getFloatValue());
        else return 2;
    }
    return render(juce::File::getCurrentWorkingDirectory().getChildFile(argv[1]),
                  juce::File::getCurrentWorkingDirectory().getChildFile(argv[2]),plugins,bypass,db)?0:1;
}
