#include "Live2024Rack.h"
namespace {
juce::String u(const char* x){return juce::String::fromUTF8(x);}
struct ApplyPreset : juce::ExtensionsVisitor {
    const live2024::Effect& source;
    bool same=false,loaded=false;
    explicit ApplyPreset(const live2024::Effect& f):source(f){}
    void visitVST3Client(const VST3Client& v) override {
        const auto current=v.getPreset();
        if(current.getSize()<48)return;
        const auto* bytes=static_cast<const char*>(current.getData());
        same=std::string_view(bytes,4)=="VST3"&&std::string_view(bytes+8,32)==source.cid;
        if(!same)return;
        const auto p=live2024::preset(source);
        loaded=!p.empty()&&v.setPreset(juce::MemoryBlock(p.data(),p.size()));
    }
};
juce::String id(juce::String s){return s.toLowerCase().retainCharacters("abcdefghijklmnopqrstuvwxyz0123456789");}
juce::Array<juce::File> pluginFiles(){
    juce::Array<juce::File> roots,files;
  #if JUCE_WINDOWS
    for(const auto& root:{juce::SystemStats::getEnvironmentVariable("CommonProgramFiles",{}),
                         juce::SystemStats::getEnvironmentVariable("CommonProgramW6432",{})})
        if(juce::File::isAbsolutePath(root))roots.addIfNotAlreadyThere(juce::File(root).getChildFile("VST3"));
    const auto local=juce::SystemStats::getEnvironmentVariable("LOCALAPPDATA",{});
    if(juce::File::isAbsolutePath(local))roots.addIfNotAlreadyThere(juce::File(local).getChildFile("Programs/Common/VST3"));
  #endif
    for(const auto& root:roots)if(root.isDirectory())
        for(const auto& file:root.findChildFiles(juce::File::findFilesAndDirectories,true,"*.vst3")){
            const auto name=id(file.getFileNameWithoutExtension());
            // Only known installed families in standard directories, never a binary next to the project.
            if((name.startsWith("waveshell")&&!name.contains("soundgrid"))||name.contains("fabfilterproq3")
              ||name.contains("fabfilterproc2")||name.contains("autotunepro")||name=="autokey"
              ||name.contains("red2eq")||name.contains("artsacoustic")||name.contains("tracks"))
                files.addIfNotAlreadyThere(file);
        }
    return files;
}
bool fromFileFor(const juce::File& file,const live2024::Effect& e){
    const auto f=id(file.getFileNameWithoutExtension());
    const auto name=id(u(e.name.c_str()));
    if(name.startsWith("fabfilter"))return f==name;
    if(name=="autotunepro")return f.contains(name);
    if(name=="autokey")return f.contains(name);
    if(name=="red2eq"||name=="trackscs"||name=="artsacousticreverb")
        return f.contains(name);
    return f.startsWith("waveshell");
}
std::pair<int,int> stereoOrMono(juce::AudioPluginInstance& p){
    p.disableNonMainBuses();
    for(const auto& [i,o]:std::array<std::pair<int,int>,4>{{{2,2},{1,1},{1,2},{2,1}}}){
        auto b=p.getBusesLayout();if(b.inputBuses.isEmpty()||b.outputBuses.isEmpty())break;
        b.inputBuses.set(0,i==1?juce::AudioChannelSet::mono():juce::AudioChannelSet::stereo());
        b.outputBuses.set(0,o==1?juce::AudioChannelSet::mono():juce::AudioChannelSet::stereo());
        if(p.setBusesLayout(b)&&p.getTotalNumInputChannels()==i&&p.getTotalNumOutputChannels()==o)return {i,o};
    }
    return {0,0};
}
}
Live2024Rack::~Live2024Rack(){
    for(auto& list:chains)for(auto& insert:list)if(insert.plugin)insert.plugin->releaseResources();
}
bool Live2024Rack::Insert::prepare(double sr,int n){
    if(!plugin)return false;
    plugin->releaseResources();plugin->setRateAndBufferSizeDetails(sr,n);
    plugin->prepareToPlay(sr,n);
    return plugin->getTotalNumInputChannels()==in&&plugin->getTotalNumOutputChannels()==out;
}
bool Live2024Rack::Insert::process(juce::AudioBuffer<float>& stereo,int n,juce::MidiBuffer& events){
    if(in==1){
        auto* l=stereo.getWritePointer(0);const auto* r=stereo.getReadPointer(1);
        for(int i=0;i<n;++i)l[i]=.5f*(l[i]+r[i]);
        if(out==2)stereo.clear(1,0,n);
    }
    juce::AudioBuffer<float> view(stereo.getArrayOfWritePointers(),std::max(in,out),n);
    events.clear();plugin->processBlock(view,events);
    if(out==1)stereo.copyFrom(1,0,stereo,0,0,n);
    for(int c=0;c<2;++c)for(int i=0;i<n;++i)
        if(!std::isfinite(stereo.getSample(c,i))||std::abs(stereo.getSample(c,i))>12.f)return false;
    return true;
}
std::unique_ptr<Live2024Rack> Live2024Rack::load(const live2024::Profile& p,juce::AudioPluginFormatManager& formats,
                                                double sr,int n,juce::String& report){
    auto rack=std::make_unique<Live2024Rack>();
    const auto files=pluginFiles();
    struct Inventory {juce::File file;std::vector<juce::PluginDescription> descriptions;bool scanned=false;};
    std::vector<Inventory> inventory;
    for(const auto& file:files)inventory.push_back({file,{},false});
    juce::StringArray succeeded,missing;
    const auto at=[](const std::string& bus){
        return bus=="MIC"?Mic:bus=="BEAT"?Beat:bus=="VERB"?Verb:bus=="VERB 2"?Plate:bus=="DELAY"?Echo:Master;
    };
    for(const auto& effect:p.effects){
        const auto label=u(effect.bus.c_str())+" "+juce::String(effect.slot)+" · "+u(effect.name.c_str());
        bool loaded=false,seen=false,mismatch=false;
        for(auto& entry:inventory){
            if(!fromFileFor(entry.file,effect))continue;
            if(!entry.scanned){
                entry.scanned=true;
                juce::OwnedArray<juce::PluginDescription> descriptions;
                for(int i=0;i<formats.getNumFormats();++i){
                    auto* f=formats.getFormat(i);
                    if(f&&f->getName()=="VST3")f->findAllTypesForFile(descriptions,entry.file.getFullPathName());
                }
                for(auto* d:descriptions)if(d)entry.descriptions.push_back(*d);
            }
            for(const auto& description:entry.descriptions){
                const auto x=id(description.name),want=id(u(effect.name.c_str()));
                if(x!=want&&id(description.manufacturerName+description.name)!=want
                    &&!(want.startsWith("fabfilter")&&"fabfilter"+x==want))continue;
                seen=true;juce::String error;
                auto plugin=formats.createPluginInstance(description,sr,n,error);
                if(!plugin)continue;
                ApplyPreset check(effect);plugin->getExtensions(check);
                if(!check.same){mismatch=true;continue;}
                if(!check.loaded)continue;
                auto [in,out]=stereoOrMono(*plugin);
                if(in==0)continue;
                Insert insert{std::move(plugin),in,out};
                if(!insert.prepare(sr,n))continue;
                juce::AudioBuffer<float> signal(2,n);
                juce::MidiBuffer events;events.ensureSize(4096);
                bool finite=true;
                double outEnergy=0;
                for(int block=0;block<12&&finite;++block){
                    for(int i=0;i<n;++i){
                        const float s=.045f*std::sin(6.283185307179586*463.*(block*n+i)/sr);
                        signal.setSample(0,i,s);signal.setSample(1,i,s);
                    }
                    finite=insert.process(signal,n,events);
                    if(block>=6)for(int i=0;i<n;++i){
                        const float x=signal.getSample(0,i);
                        outEnergy+=double(x)*x;
                    }
                }
                // Delays, pitch correction and hard gates need not respond to this short tone.
                // For ordinary EQ/compression a silent load is insufficient.
                const bool canBeSilent=at(effect.bus)==Verb||at(effect.bus)==Plate||at(effect.bus)==Echo
                    ||effect.name=="NS1 Mono"||effect.name=="Auto-Key"||effect.name=="Auto-Tune Pro"
                    ||effect.name=="SoundShifter Pitch Stereo";
                if(!finite||(!canBeSilent&&outEnergy<1.e-10)||insert.latency()<0||insert.latency()>int(sr*.25)){
                    insert.plugin->releaseResources();continue;
                }
                insert.plugin->reset();
                rack->chains[at(effect.bus)].push_back(std::move(insert));
                succeeded.add(label);loaded=true;break;
            }
            if(loaded)break;
        }
        if(!loaded)missing.add(label+(mismatch?u(" · khác mã plugin"):seen?u(" · chưa nhận preset hoặc không đạt thử tín hiệu"):u(" · chưa tìm thấy bản tương thích")));
    }
    for(std::size_t i=0;i<3;++i){rack->send[i]=vocal::dbToGain(float(p.micSendDb[i]));rack->fxGain[i]=vocal::dbToGain(float(p.returnDb[i]));}
    rack->micGain=vocal::dbToGain(float(p.micDb));rack->beatGain=vocal::dbToGain(float(p.beatDb));rack->masterGain=vocal::dbToGain(float(p.masterDb));
    rack->checked=missing.isEmpty()&&succeeded.size()==20;
    rack->prepare(sr,n);
    report=u("HÁT LIVE 2024: ")+juce::String(succeeded.size())+u("/20 ô nhận đúng mã và trạng thái.");
    if(!missing.isEmpty())report+=u("\nChưa bật để tránh sai màu:\n")+missing.joinIntoString("\n");
    else if(!rack->ready())report+=u("\nĐủ plugin nhưng cấu hình âm thanh hoặc độ trễ chưa đạt.");
    else report+=u("\nĐã nạp tuyến riêng MIC, BEAT, 3 FX và MASTER. Auto-Tune giữ key lưu trong project.");
    return rack;
}
void Live2024Rack::prepare(double sr,int n){
    maximum=n;phaseDelay=0;masterLatency=0;
    voice.setSize(2,n);beatWork.setSize(2,n);result.setSize(2,n);
    for(auto& b:returns)b.setSize(2,n);
    for(auto& a:delay)for(auto& line:a)line.prepare(sr,2.);
    midi.ensureSize(8192);
    if(!checked)return;
    std::array<int,Count> path{};
    for(std::size_t i=0;i<chains.size();++i)for(auto& j:chains[i]){
        if(!j.prepare(sr,n)||j.latency()<0||j.latency()>int(sr*.25)){checked=false;return;}
        path[i]+=j.latency();
    }
    latencies={path[Mic],path[Beat],path[Mic]+path[Verb],path[Mic]+path[Plate],path[Mic]+path[Echo]};
    phaseDelay=*std::max_element(latencies.begin(),latencies.end());masterLatency=path[Master];
    if(phaseDelay+masterLatency>int(sr*.5))checked=false;
}
void Live2024Rack::reset(){
    for(auto& a:delay)for(auto& line:a)line.reset();
    for(auto& list:chains)for(auto& insert:list)insert.plugin->reset();
}
bool Live2024Rack::run(Bus b,juce::AudioBuffer<float>& z,int n){
    for(auto& ins:chains[b])if(!ins.process(z,n,midi))return false;
    return true;
}
void Live2024Rack::render(const float* mic,bool monitoring,float phoneGain,const juce::AudioBuffer<float>& beat,
                         float* const* output,int channels,int n){
    if(!checked||n<=0||n>maximum)return;
    auto fail=[this]{checked=false;micPeak=0;mixPeak=0;fxPeak=0;};
    micPeak=0;mixPeak=0;fxPeak=0;
    for(int c=0;c<2;++c)for(int i=0;i<n;++i){
        const float x=mic&&monitoring&&std::isfinite(mic[i])?mic[i]*.70710678f:0.f;
        voice.setSample(c,i,x);beatWork.setSample(c,i,beat.getSample(c,i));
    }
    if(!run(Mic,voice,n)||!run(Beat,beatWork,n)){fail();return;}
    for(int c=0;c<2;++c){
        voice.applyGain(c,0,n,micGain*phoneGain);
        beatWork.applyGain(c,0,n,beatGain);
        for(std::size_t j=0;j<3;++j)returns[j].copyFrom(c,0,voice.getReadPointer(c),n,send[j]);
    }
    for(std::size_t j=0;j<3;++j){
        if(!run(static_cast<Bus>(Verb+j),returns[j],n)){fail();return;}
        returns[j].applyGain(0,n,fxGain[j]);
    }
    const auto align=[&](int path,int c,float x){
        auto& d=delay[path][c];const auto lag=phaseDelay-latencies[path];
        const float y=lag>0?d.tap(static_cast<std::size_t>(lag)):x;
        d.push(x);return y;
    };
    float p=0,w=0;
    for(int c=0;c<2;++c)for(int i=0;i<n;++i){
        const auto v=align(0,c,voice.getSample(c,i));
        const auto m=align(1,c,beatWork.getSample(c,i));
        float f=0;for(int j=0;j<3;++j)f+=align(j+2,c,returns[j].getSample(c,i));
        p=std::max(p,std::abs(v));w=std::max(w,std::abs(f));
        result.setSample(c,i,m+v+f);
    }
    if(!run(Master,result,n)){fail();return;}
    float max=0;
    for(int c=0;c<2;++c)for(int i=0;i<n;++i){
        const float sample=std::clamp(result.getSample(c,i)*masterGain,-.995f,.995f);
        if(c<channels&&output[c])output[c][i]=sample;max=std::max(max,std::abs(sample));
    }
    micPeak=p;fxPeak=w;mixPeak=max;
}
