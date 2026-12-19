#include "VendorVocalRack.h"
#include <juce_core/juce_core.h>
#include <cmath>
#include <initializer_list>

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
    const auto read=[&](float a){
        const auto s=target->getText(a,128).trim().toLowerCase();
        if(s.contains("inf")&&s.startsWithChar('-'))return -160.f;
        if(!s.contains("db")||!s.containsAnyOf("0123456789"))return 999.f;
        return s.getFloatValue();
    };
    float a=target->getValueForText(juce::String(value,1)+" dB");
    const auto good=[&](float raw){return std::isfinite(raw)&&raw>=0&&raw<=1&&std::abs(read(raw)-value)<.35f;};
    if(!good(a)){
        if(read(0.f)>value||read(1.f)<value||read(1.f)>200.f)return false;
        float lo=0.f,hi=1.f;
        for(int i=0;i<22;++i){
            const float mid=.5f*(lo+hi),actual=read(mid);
            if(actual>200.f)return false;
            if(actual<value)lo=mid;else hi=mid;
        }
        a=.5f*(lo+hi);
        if(!good(a))return false;
    }
    target->setValueNotifyingHost(a);
    return good(target->getValue());
}
// Configuration is attempted only on a new verified FabFilter instance.
// Numeric VST automation values come from the plug-in's own display parser.
juce::AudioProcessorParameter* forBand(juce::AudioPluginInstance& p,int band,
                                      std::initializer_list<const char*> names){
    const auto prefix="band"+juce::String(band);
    juce::AudioProcessorParameter* target=nullptr;
    for(auto* param:p.getParameters()){
        if(!param)continue;
        for(auto* name:names){
            if(token(param->getName(128))!=prefix+name)continue;
            if(target&&target!=param)return nullptr;
            target=param;break;
        }
    }
    return target;
}
bool setBandChoice(juce::AudioProcessorParameter& p,std::initializer_list<const char*> choices){
    auto accept=[&](float a){
        const auto label=token(p.getText(a,128));
        for(auto* choice:choices)if(label==choice)return true;
        return false;
    };
    if(accept(p.getValue()))return true;
    const int count=juce::jlimit(2,64,p.getNumSteps());
    for(int i=0;i<count;++i){
        const float a=static_cast<float>(i)/(count-1);
        if(!accept(a))continue;
        p.setValueNotifyingHost(a);
        return accept(p.getValue());
    }
    return false;
}
bool setBandReal(juce::AudioProcessorParameter& p,float expected,bool frequency){
    const auto verify=[&](float a){
        const auto display=p.getText(a,128).trim().toLowerCase();
        const bool khz=display.contains("khz");
        if(frequency?!display.contains("hz"):!display.contains("db"))return false;
        const float parsed=display.getFloatValue()*(frequency&&khz?1000.f:1.f);
        return std::isfinite(parsed)&&std::abs(parsed-expected)<(frequency?expected*.05f:.35f);
    };
    const juce::String formatted[]{juce::String(expected,1)+(frequency?" Hz":" dB"),juce::String(expected,1)};
    for(const auto& val:formatted){
        const float a=p.getValueForText(val);
        if(!std::isfinite(a)||a<0||a>1||!verify(a))continue;
        p.setValueNotifyingHost(a);
        if(verify(p.getValue()))return true;
    }
    return false;
}
juce::AudioProcessorParameter* uniqueControl(juce::AudioPluginInstance& p,std::initializer_list<const char*> keys){
    juce::AudioProcessorParameter* found=nullptr;
    for(auto* param:p.getParameters()){
        if(!param)continue;
        const auto key=token(param->getName(128));
        for(auto* k:keys)if(key==k){if(found&&found!=param)return nullptr;found=param;break;}
    }
    return found;
}
bool setUnit(juce::AudioProcessorParameter& p,float value,bool seconds,float tolerance){
    auto verify=[&](float a){
        const auto s=p.getText(a,128).trim().toLowerCase();
        if(!std::isfinite(a)||a<0||a>1||!s.containsAnyOf("0123456789"))return false;
        const float n=s.getFloatValue();
        if(seconds){
            if(!s.contains("s"))return false;
            return std::abs(n*(s.contains("ms")?.001f:1.f)-value)<=tolerance;
        }
        return s.contains("%")&&std::abs(n-value)<=tolerance;
    };
    if(verify(p.getValue()))return true;
    const juce::String labels[]{juce::String(value,3)+(seconds?" s":" %"),juce::String(seconds?value*1000.f:value,2)+(seconds?" ms":"%")};
    for(const auto& label:labels){
        const auto a=p.getValueForText(label);
        if(verify(a)){p.setValueNotifyingHost(a);if(verify(p.getValue()))return true;}
    }
    return false;
}
bool setTimelessRatio(juce::AudioProcessorParameter& p,float desired){
    const auto read=[&](float raw){
        const auto s=p.getText(raw,128).trim();
        return s.containsAnyOf("0123456789")?s.getFloatValue()*(s.contains("%")?.01f:1.f):-1.f;
    };
    if(std::abs(read(p.getValue())-desired)<=.012f)return true;
    if(read(0.f)<0.f||read(0.f)>desired+.012f||read(1.f)<desired-.012f)return false;
    float lo=0.f,hi=1.f;
    for(int i=0;i<20;++i){
        const float mid=.5f*(lo+hi);
        const auto x=read(mid);
        if(x<0.f)return false;
        if(x<desired)lo=mid;else hi=mid;
    }
    const float raw=desired==0.f?0.f:.5f*(lo+hi);
    if(std::abs(read(raw)-desired)>.012f)return false;
    p.setValueNotifyingHost(raw);
    return std::abs(read(p.getValue())-desired)<=.012f;
}
bool setExternalTail(juce::AudioPluginInstance& p,VendorVocalRack::Slot slot,float time,float preMs,float feedback){
    if(slot==VendorVocalRack::Echo){
        auto* syncL=uniqueControl(p,{"delay1sync"});auto* syncR=uniqueControl(p,{"delay2sync"});
        auto* left=uniqueControl(p,{"delay1time"});auto* right=uniqueControl(p,{"delay2time"});
        auto* fb=uniqueControl(p,{"delay1feedback"});auto* fbR=uniqueControl(p,{"delay2feedback"});
        auto* crossL=uniqueControl(p,{"delay1crossfeedback"});auto* crossR=uniqueControl(p,{"delay2crossfeedback"});
        return syncL&&syncR&&left&&right&&fb&&fbR&&crossL&&crossR
            &&setBandChoice(*syncL,{"free"})&&setBandChoice(*syncR,{"free"})
            &&setUnit(*left,time,true,.010f)&&setUnit(*right,time,true,.010f)
            &&setTimelessRatio(*fb,feedback*.01f)&&setTimelessRatio(*fbR,feedback*.01f)
            &&setTimelessRatio(*crossL,0.f)&&setTimelessRatio(*crossR,0.f);
    }
    auto* space=uniqueControl(p,{"space"});
    auto* pre=uniqueControl(p,{"predelay"});
    return space&&pre&&setUnit(*space,time,true,.12f)&&setUnit(*pre,preMs*.001f,true,.010f);
}
bool wetProgram(juce::AudioPluginInstance& p,VendorVocalRack::Slot slot){
    if(slot==VendorVocalRack::Echo){
        auto* dry=uniqueControl(p,{"dryenabled"});
        if(!dry||!setBandChoice(*dry,{"disabled","off","false","0"})||!adjustDb(p,"Wet Level",0.f))return false;
    }else{
        auto* mix=uniqueControl(p,{"mix","drywet","wetdry","outputmix"});
        if(!mix||!setUnit(*mix,100.f,false,1.f))return false;
    }
    return setExternalTail(p,slot,slot==VendorVocalRack::ShortRoom?.48f:slot==VendorVocalRack::LongRoom?1.65f:.175f,
                           slot==VendorVocalRack::ShortRoom?0.f:52.f,14.f);
}
bool colorCurve(juce::AudioPluginInstance& p,bool live){
    constexpr float liveHz[]{77.f,265.f,3100.f,5600.f,1330.f},liveDb[]{0.f,-2.6f,-.8f,1.3f,1.45f};
    constexpr float studioHz[]{210.f,2350.f},studioDb[]{-1.6f,2.4f};
    for(int i=0;i<(live?5:2);++i){
        const int n=i+1;
        auto* used=forBand(p,n,{"used"});
        auto* enabled=forBand(p,n,{"enabled","enable","active","state"});
        if(!used&&!enabled)return false;
        if(used&&!setBandChoice(*used,{"on","enabled","used","yes","true","1"}))return false;
        if(enabled&&!setBandChoice(*enabled,{"on","enabled","active","yes","true","1"}))return false;
        auto* shape=forBand(p,n,{"shape","type","filtertype"});
        auto* freq=forBand(p,n,{"frequency","freq"});
        auto* gain=forBand(p,n,{"gain"});
        if(!shape||!freq||!gain)return false;
        const bool shapeOk=live&&i==0?setBandChoice(*shape,{"lowcut","highpass"}):
            live&&i==3?setBandChoice(*shape,{"highshelf"}):setBandChoice(*shape,{"bell","peak","peaking"});
        if(!shapeOk||!setBandReal(*freq,live?liveHz[i]:studioHz[i],true)
           ||(!(live&&i==0)&&!setBandReal(*gain,live?liveDb[i]:studioDb[i],false)))return false;
        if(live&&i==2){
            if(auto* dyn=forBand(p,n,{"dynamicrange","dynamicsrange"}))
                setBandReal(*dyn,-2.1f,false);
        }
    }
    return true;
}
bool measuredColorCurve(juce::AudioPluginInstance& p,double rate,int blockSize,bool cutOnly){
    juce::AudioBuffer<float> b(2,blockSize);
    juce::MidiBuffer events;events.ensureSize(8192);
    const int blocks=juce::jmax(8,static_cast<int>(rate*.13/blockSize));
    auto gain=[&](double hz){
        p.reset();
        double out[2]{},in=0;
        for(int block=0;block<blocks;++block){
            for(int i=0;i<blockSize;++i){
                const float s=.06f*std::sin(6.283185307179586*hz*(blockSize*block+i)/rate);
                b.setSample(0,i,s);b.setSample(1,i,s);
                if(block>=blocks/2)in+=s*s;
            }
            events.clear();p.processBlock(b,events);
            if(!sane(b,blockSize)||p.getLatencySamples()!=0)return std::array<double,2>{0,0};
            if(block>=blocks/2)for(int c=0;c<2;++c)
                for(int i=0;i<blockSize;++i){const auto s=b.getSample(c,i);out[c]+=s*s;}
        }
        return std::array<double,2>{std::sqrt(out[0]/in),std::sqrt(out[1]/in)};
    };
    const auto low=gain(cutOnly?265.:210.),presence=gain(cutOnly?1330.:2350.);
    const auto top=cutOnly?gain(8100.):std::array<double,2>{1.,1.};p.reset();
    for(int channel=0;channel<2;++channel)
        if(low[channel]<(cutOnly?.60:.55)||low[channel]>(cutOnly?.88:.95)
           ||presence[channel]<(cutOnly?1.04:1.10)||presence[channel]>(cutOnly?1.35:1.65)
           ||(cutOnly&&(top[channel]<1.02||top[channel]>1.31)))
            return false;
    return true;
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
    // FabFilter's installer can put its named modules in a vendor directory.
    // Keep discovery limited to the known names and do not scan arbitrary DLLs.
    const auto standardRoots=roots;
    for(const auto& root:standardRoots)
        roots.addIfNotAlreadyThere(root.getChildFile("FabFilter"));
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
            valid[i]=valid[i].load()&&p->getLatencySamples()==0;
        }
}
void VendorVocalRack::reset(){for(auto& p:inserts)if(p)p->reset();}
bool VendorVocalRack::active(Slot slot) const noexcept {
    const auto i=static_cast<std::size_t>(slot);
    return valid[i].load()&&inserts[i]&&inserts[i]->getLatencySamples()==0;
}
bool VendorVocalRack::any() const noexcept{return active(Compressor)||active(DeEsser)||active(ColorEq);}
bool VendorVocalRack::qualify(std::unique_ptr<juce::AudioPluginInstance>& p,bool wet){
    if(!p)return false;
    auto stereo=p->getBusesLayout();
    if(stereo.inputBuses.isEmpty()||stereo.outputBuses.isEmpty())return false;
    stereo.inputBuses.set(0,juce::AudioChannelSet::stereo());
    stereo.outputBuses.set(0,juce::AudioChannelSet::stereo());
    for(int i=1;i<stereo.inputBuses.size();++i)stereo.inputBuses.set(i,juce::AudioChannelSet::disabled());
    for(int i=1;i<stereo.outputBuses.size();++i)stereo.outputBuses.set(i,juce::AudioChannelSet::disabled());
    if(!p->setBusesLayout(stereo)||p->getTotalNumInputChannels()!=2||p->getTotalNumOutputChannels()!=2)return false;
    p->setRateAndBufferSizeDetails(sampleRate,maximum);p->prepareToPlay(sampleRate,maximum);
    juce::AudioBuffer<float> synthetic(2,maximum);synthetic.clear();
    // Some VST3s update PDC only after the processing thread consumes automation.
    if(p->getLatencySamples()!=0){
        for(int block=0;block<3&&p->getLatencySamples()!=0;++block){
            synthetic.clear();midi.clear();p->processBlock(synthetic,midi);
        }
        if(p->getLatencySamples()!=0){p->releaseResources();return false;}
    }
    if(wet){
        double early=0,tail=0;
        for(int frame=0;frame<static_cast<int>(sampleRate*1.8);frame+=maximum){
            synthetic.clear();
            if(frame==0){synthetic.setSample(0,0,.2f);synthetic.setSample(1,0,.2f);}
            midi.clear();p->processBlock(synthetic,midi);
            if(!sane(synthetic,maximum)||p->getLatencySamples()!=0){p->releaseResources();return false;}
            for(int i=0;i<maximum;++i)for(int c=0;c<2;++c){
                const auto x=synthetic.getSample(c,i);
                if(frame+i<static_cast<int>(sampleRate*.004))early+=x*x;else tail+=x*x;
            }
        }
        if(early>.0003||tail<1.e-7){p->releaseResources();return false;}
        p->reset();return true;
    }
    double out=0;
    for(int block=0;block<6;++block){
        for(int i=0;i<maximum;++i){
            const auto t=(i+maximum*block)/sampleRate;
            const float x=static_cast<float>(.075*std::sin(2*3.14159265359*197*t)+.022*std::sin(2*3.14159265359*5030*t));
            synthetic.setSample(0,i,x);synthetic.setSample(1,i,x);
        }
        midi.clear();p->processBlock(synthetic,midi);
        if(!sane(synthetic,maximum)||p->getLatencySamples()!=0){p->releaseResources();return false;}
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
namespace {
bool liveOptoProgram(juce::AudioPluginInstance& p){
    auto* style=uniqueControl(p,{"style"});auto* atk=uniqueControl(p,{"attack"});
    auto* rel=uniqueControl(p,{"release"});auto* makeup=uniqueControl(p,{"autogain"});
    auto* ahead=uniqueControl(p,{"lookaheadenabled"});
    if(!style||!atk||!rel||!makeup||!ahead
        ||!setBandChoice(*style,{"opto"})||!setBandChoice(*makeup,{"off","disabled","false","0"})
        ||!setBandChoice(*ahead,{"off","disabled","false","0"})
        ||!setUnit(*atk,.016f,true,.003f)||!setUnit(*rel,.122f,true,.012f))return false;
    auto* ratio=uniqueControl(p,{"ratio"});
    if(ratio){
        auto isThree=[&](float raw){const auto v=ratio->getText(raw,128);return v.contains(":")&&std::abs(v.getFloatValue()-3.f)<.12f;};
        const auto raw=ratio->getValueForText("3.00:1");
        if(isThree(raw))ratio->setValueNotifyingHost(raw);
    }
    return true;
}
bool saturnProgram(juce::AudioPluginInstance& p){
    auto* style=forBand(p,1,{"style"});auto* drive=forBand(p,1,{"drive"});auto* mix=uniqueControl(p,{"mix"});
    return style&&drive&&mix&&setBandChoice(*style,{"warmtube"})
        &&setUnit(*drive,39.f,false,2.f)&&setUnit(*mix,42.f,false,2.f);
}
}
juce::String VendorVocalRack::loadKnown(juce::AudioPluginFormatManager& formats,bool liveProfile){
    constexpr struct Spec{Slot slot;const char* file;const char* id;float threshold;} known[]{
        {Compressor,"FabFilter Pro-C 2.vst3","fabfilterproc2",-18.f},
        {DeEsser,"FabFilter Pro-DS.vst3","fabfilterprods",-25.f},
        {ColorEq,"FabFilter Pro-Q 3.vst3","fabfilterproq3",0.f},
        {ShortRoom,"FabFilter Pro-R.vst3","fabfilterpror",0.f},
        {LongRoom,"FabFilter Pro-R.vst3","fabfilterpror",0.f},
        {Echo,"FabFilter Timeless 2.vst3","fabfiltertimeless2",0.f},
        {Saturation,"FabFilter Saturn 2.vst3","fabfiltersaturn2",0.f}
    };
    auto roots=pluginRoots();
    juce::StringArray enabled,internal;
    for(auto [slot,module,id,threshold]:known){
        if(!liveProfile&&slot>=ShortRoom)continue;
        if(active(slot)){enabled.add(inserts[slot]->getName());continue;}
        std::unique_ptr<juce::AudioPluginInstance> p;
        for(const auto& base:roots){
            const auto file=base.getChildFile(module);
            if(!file.exists())continue;
            discovered[slot]=true;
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
        bool loaded=false;
        if(slot==ColorEq){
            if(p&&colorCurve(*p,liveProfile)&&qualify(p)){
                if(measuredColorCurve(*p,sampleRate,maximum,liveProfile)){
                    if(inserts[slot])inserts[slot]->releaseResources();
                    inserts[slot]=std::move(p);valid[slot]=true;loaded=true;
                }else p->releaseResources();
            }
        }else if(slot==Saturation){
            if(p&&saturnProgram(*p))loaded=installForTest(slot,std::move(p));
        }else if(slot>=ShortRoom){
            if(p&&wetProgram(*p,slot)&&qualify(p,true)){
                if(inserts[slot])inserts[slot]->releaseResources();
                inserts[slot]=std::move(p);valid[slot]=true;loaded=true;
            }
        }else if(p&&adjustDb(*p,"Threshold",liveProfile&&slot==Compressor?-27.f:threshold)){
            if(liveProfile&&slot==Compressor&&!liveOptoProgram(*p))continue;
            if(slot==DeEsser){
                if(auto* mode=uniqueControl(*p,{"bandprocessing","processingmode","processing","bandmode"}))
                    setBandChoice(*mode,{"wideband","wide"});
                if(auto* os=uniqueControl(*p,{"oversampling"}))setBandChoice(*os,{"off","1x","none"});
                if(auto* look=uniqueControl(*p,{"lookaheadenable","lookaheadenabled","lookaheadon","lookaheadactive"}))
                    setBandChoice(*look,{"off","0","disabled","false","no"});
                if(auto* time=uniqueControl(*p,{"lookahead","lookaheadtime"}))
                    setUnit(*time,0.f,true,.0002f);
            }
            loaded=installForTest(slot,std::move(p));
        }
        if(loaded)enabled.add(inserts[slot]->getName());
        else internal.add(slot==Compressor?u("Nén"):slot==DeEsser?u("Giảm xì"):
            slot==ColorEq?u("EQ V3"):slot==ShortRoom?u("Vang ngắn"):slot==LongRoom?u("Vang dài"):slot==Echo?u("Echo"):u("Màu ấm"));

    }
    return (enabled.isEmpty()?u("Chưa bật được plugin ngoài đã kiểm tra."):u("Đang dùng: ")+enabled.joinIntoString(", "))
        +(internal.isEmpty()?juce::String{}:u(" · Bộ có sẵn: ")+internal.joinIntoString(", "))
        +u(" · Vang có sẵn; Auto-Tune độc lập.");
}
void VendorVocalRack::setLiveAmbience(float longSec,float preDelayMs,float echoMs,float feedback){
    if(active(LongRoom)&&!setExternalTail(*inserts[LongRoom],LongRoom,longSec,preDelayMs,0.f))valid[LongRoom]=false;
    if(active(Echo)&&!setExternalTail(*inserts[Echo],Echo,echoMs*.001f,0.f,feedback*100.f))valid[Echo]=false;
}
bool VendorVocalRack::processSlot(Slot slot,juce::AudioBuffer<float>& stereo,int frames){
    if(frames<=0||frames>maximum||stereo.getNumChannels()<2||!active(slot))return false;
    for(int c=0;c<2;++c)backup.copyFrom(c,0,stereo,c,0,frames);
    juce::AudioBuffer<float> view(stereo.getArrayOfWritePointers(),2,frames);
    midi.clear();inserts[slot]->processBlock(view,midi);
    if(sane(view,frames)&&inserts[slot]->getLatencySamples()==0)return true;
    for(int c=0;c<2;++c)stereo.copyFrom(c,0,backup,c,0,frames);
    valid[slot]=false;
    return false;
}
void VendorVocalRack::process(juce::AudioBuffer<float>& stereo,int frames,bool includeColor){
    for(auto slot:{ColorEq,Compressor,DeEsser})
        if(slot!=ColorEq||includeColor)processSlot(slot,stereo,frames);
}
}
