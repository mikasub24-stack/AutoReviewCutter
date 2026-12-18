#include "VendorVocalRack.h"
#include <juce_core/juce_core.h>
#include <cmath>

namespace vocal {
namespace {
juce::String u(const char* text){return juce::String::fromUTF8(text);}
juce::String token(juce::String s){return s.toLowerCase().retainCharacters("abcdefghijklmnopqrstuvwxyz0123456789");}
bool sane(const juce::AudioBuffer<float>& b,int frames){
    for(int c=0;c<2;++c){
        const auto* samples=b.getReadPointer(c);
        for(int i=0;i<frames;++i)if(!std::isfinite(samples[i])||std::abs(samples[i])>8.f)return false;
    }
    return true;
}
// Only modify a documented, unambiguous control. Do not guess normalized scales.
bool adjustDb(juce::AudioPluginInstance& p,const juce::String& name,float value){
    juce::AudioProcessorParameter* target=nullptr;
    for(auto* param:p.getParameters()){
        if(!param||token(param->getName(128))!=token(name))continue;
        if(target)return false;
        target=param;
    }
    if(!target)return false;
    const float a=target->getValueForText(juce::String(value,1)+" dB");
    if(!std::isfinite(a)||a<0||a>1)return false;
    const auto expected=target->getText(a,128).trim();
    if(!expected.containsIgnoreCase("dB")||std::abs(expected.getFloatValue()-value)>.35f)return false;
    target->setValueNotifyingHost(a);
    return std::abs(target->getValue()-a)<.003f;
}
juce::Array<juce::File> pluginRoots(){
    juce::Array<juce::File> roots;
   #if JUCE_WINDOWS
    auto add=[&](const juce::String& base,const juce::String& relative){
        if(juce::File::isAbsolutePath(base))roots.addIfNotAlreadyThere(juce::File(base).getChildFile(relative));
    };
    add(juce::SystemStats::getEnvironmentVariable("LOCALAPPDATA",{}),"Programs/Common/VST3");
    // LocalAppData can be virtualized by the Windows app container.
    add(juce::File::getSpecialLocation(juce::File::userHomeDirectory).getFullPathName(),"AppData/Local/Programs/Common/VST3");
    add(juce::SystemStats::getEnvironmentVariable("CommonProgramW6432",{}),"VST3");
    add(juce::SystemStats::getEnvironmentVariable("CommonProgramFiles",{}),"VST3");
   #endif
    return roots;
}
}
void VendorVocalRack::prepare(double rate,int maxBlock){
    sampleRate=rate;maximum=juce::jmax(1,maxBlock);
    backup.setSize(2,maximum);midi.ensureSize(8192);
    for(std::size_t i=0;i<inserts.size();++i)
        if(auto* p=inserts[i].get()){
            p->releaseResources();p->setRateAndBufferSizeDetails(sampleRate,maximum);
            p->prepareToPlay(sampleRate,maximum);
            valid[i]=p->getLatencySamples()==0;
        }
}
void VendorVocalRack::reset(){for(auto& p:inserts)if(p)p->reset();}
bool VendorVocalRack::active(Slot slot) const noexcept {
    const auto i=static_cast<std::size_t>(slot);
    return valid[i].load()&&inserts[i]&&inserts[i]->getLatencySamples()==0;
}
bool VendorVocalRack::any() const noexcept{return active(Compressor)||active(DeEsser);}
bool VendorVocalRack::qualify(std::unique_ptr<juce::AudioPluginInstance>& p){
    if(!p)return false;
    auto stereo=p->getBusesLayout();
    if(stereo.inputBuses.isEmpty()||stereo.outputBuses.isEmpty())return false;
    stereo.inputBuses.set(0,juce::AudioChannelSet::stereo());
    stereo.outputBuses.set(0,juce::AudioChannelSet::stereo());
    for(int i=1;i<stereo.inputBuses.size();++i)stereo.inputBuses.set(i,juce::AudioChannelSet::disabled());
    for(int i=1;i<stereo.outputBuses.size();++i)stereo.outputBuses.set(i,juce::AudioChannelSet::disabled());
    if(!p->setBusesLayout(stereo)||p->getTotalNumInputChannels()!=2||p->getTotalNumOutputChannels()!=2)return false;
    p->setRateAndBufferSizeDetails(sampleRate,maximum);p->prepareToPlay(sampleRate,maximum);
    if(p->getLatencySamples()!=0){p->releaseResources();return false;}
    juce::AudioBuffer<float> synthetic(2,maximum);synthetic.clear();
    double out=0;
    for(int block=0;block<6;++block){
        for(int i=0;i<maximum;++i){
            const auto t=(i+maximum*block)/sampleRate;
            const float x=static_cast<float>(.075*std::sin(2*3.14159265359*197*t)+.022*std::sin(2*3.14159265359*5030*t));
            synthetic.setSample(0,i,x);synthetic.setSample(1,i,x);
        }
        midi.clear();p->processBlock(synthetic,midi);
        if(!sane(synthetic,maximum)){p->releaseResources();return false;}
        for(int i=0;i<maximum;++i)out+=std::abs(synthetic.getSample(0,i));
    }
    if(out<maximum*.003){p->releaseResources();return false;}
    p->reset();return true;
}
bool VendorVocalRack::installForTest(Slot slot,std::unique_ptr<juce::AudioPluginInstance> next){
    if(!qualify(next))return false;
    if(inserts[slot])inserts[slot]->releaseResources();
    inserts[slot]=std::move(next);valid[slot]=true;return true;
}
juce::String VendorVocalRack::loadKnown(juce::AudioPluginFormatManager& formats){
    constexpr struct Spec{Slot slot;const char* file;const char* id;float threshold;} known[]{
        {Compressor,"FabFilter Pro-C 2.vst3","fabfilterproc2",-18.f},
        {DeEsser,"FabFilter Pro-DS.vst3","fabfilterprods",-25.f}
    };
    auto roots=pluginRoots();
    juce::StringArray enabled,internal;
    for(auto [slot,module,id,threshold]:known){
        if(active(slot)){enabled.add(inserts[slot]->getName());continue;}
        std::unique_ptr<juce::AudioPluginInstance> p;
        for(const auto& base:roots){
            const auto file=base.getChildFile(module);
            if(!file.exists())continue;
            juce::OwnedArray<juce::PluginDescription> descriptions;
            for(auto* format:formats.getFormats())
                if(format&&format->getName()=="VST3")format->findAllTypesForFile(descriptions,file.getFullPathName());
            for(auto* d:descriptions)if(d&&token(d->manufacturerName)=="fabfilter"&&
                    (token(d->name)==id||token("FabFilter "+d->name)==id)){
                juce::String error;p=formats.createPluginInstance(*d,sampleRate,maximum,error);
                if(p)break;
            }
            if(p)break;
        }
        // If control verification fails, do not present an untouched factory preset as a tuned mix.
        if(p&&adjustDb(*p,"Threshold",threshold)&&installForTest(slot,std::move(p)))enabled.add(inserts[slot]->getName());
        else internal.add(slot==Compressor?u("Nén"):u("Giảm xì"));
    }
    return (enabled.isEmpty()?u("Chưa bật được plugin ngoài đã kiểm tra."):u("Đang dùng: ")+enabled.joinIntoString(", "))
        +(internal.isEmpty()?juce::String{}:u(" · Bộ có sẵn: ")+internal.joinIntoString(", "))
        +u(" · EQ và vang có sẵn giữ nguyên; Auto-Tune độc lập.");
}
void VendorVocalRack::process(juce::AudioBuffer<float>& stereo,int frames){
    if(frames<=0||frames>maximum||stereo.getNumChannels()<2)return;
    for(auto slot:{Compressor,DeEsser}){
        if(!active(slot))continue;
        for(int c=0;c<2;++c)backup.copyFrom(c,0,stereo,c,0,frames);
        juce::AudioBuffer<float> view(stereo.getArrayOfWritePointers(),2,frames);
        midi.clear();inserts[slot]->processBlock(view,midi);
        if(!sane(view,frames)||inserts[slot]->getLatencySamples()!=0){
            for(int c=0;c<2;++c)stereo.copyFrom(c,0,backup,c,0,frames);
            valid[slot]=false;
        }
    }
}
}
