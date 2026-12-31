#include "Live2024Rack.h"
#include "Live2024Vst3Id.h"
#include "Live2024Guard.h"
#include <vector>
#include <algorithm>
#include <fstream>
namespace {
juce::String u(const char* x){return juce::String::fromUTF8(x);}
struct ApplyPreset : juce::ExtensionsVisitor {
    const live2024::Effect& source;
    bool same=false,loaded=false;
    int stateBytes=0,presetBytes=0;
    std::string found;
    explicit ApplyPreset(const live2024::Effect& f):source(f){}
    void visitVST3Client(const VST3Client& v) override {
        const auto current=v.getPreset();
        stateBytes=int(current.getSize());
        if(current.getSize()<48)return;
        const auto* bytes=static_cast<const char*>(current.getData());
        found.assign(bytes+8,32);
        for(auto& c:found)if(c<32||c>126)c='?';
        same=std::string_view(bytes,4)=="VST3"&&std::string_view(bytes+8,32)==source.cid;
        if(!same)return;
        const auto p=live2024::preset(source);
        presetBytes=int(p.size());
        loaded=!p.empty()&&v.setPreset(juce::MemoryBlock(p.data(),p.size()));
    }
};
// The strict VST3 preset load above only succeeds if the component state, the controller's setComponentState and the
// controller's setState all answer "ok". The Waves controllers answer "not implemented"/"false" to the secondary calls even
// though their processing component accepts the state, so every Waves slot was refused. This is the restore a DAW performs:
// JUCE sets the component state, mirrors it into the controller and ignores the secondary result codes. It returns nothing,
// so acceptance is judged by reading the component state back and comparing it with the project's data.
std::vector<std::uint8_t> componentState(juce::AudioProcessor& plugin){
    juce::MemoryBlock block;
    plugin.getStateInformation(block);
    if(const auto xml=juce::AudioProcessor::getXmlFromBinary(block.getData(),int(block.getSize())))
        if(const auto* c=xml->getChildByName("IComponent")){
            juce::MemoryBlock bytes;
            if(bytes.fromBase64Encoding(c->getAllSubText())){
                const auto* p=static_cast<const std::uint8_t*>(bytes.getData());
                return std::vector<std::uint8_t>(p,p+bytes.getSize());
            }
        }
    return {};
}
double likeness(const std::vector<std::uint8_t>& a,const std::vector<std::uint8_t>& b){
    if(a.empty()||b.empty())return 0;
    const auto n=std::min(a.size(),b.size());
    std::size_t same=0;
    for(std::size_t i=0;i<n;++i)if(a[i]==b[i])++same;
    return double(same)/double(std::max(a.size(),b.size()));
}
// Waves keeps its preset as an XML tree inside a binary frame whose lengths move when a label changes. Only the tree counts,
// and the preset's display name (SetupName) is a label, not a setting. CLA-2A already held the project's exact settings and
// differed only by the name «Start Me Up», which shifted every later byte and made the byte-by-byte comparison read 67%.
std::string presetTree(const std::vector<std::uint8_t>& v){
    const std::string text(v.begin(),v.end());
    const std::string close="</PresetChunkXMLTree>";
    const auto a=text.find("<PresetChunkXMLTree"),b=text.find(close);
    if(a==std::string::npos||b==std::string::npos||b<a)return {};
    auto tree=text.substr(a,b+close.size()-a);
    const std::string label=" SetupName=\"";
    for(auto at=tree.find(label);at!=std::string::npos;at=tree.find(label,at)){
        const auto end=tree.find('"',at+label.size());
        if(end==std::string::npos)break;
        tree.erase(at,end+1-at);
    }
    return tree;
}
bool samePreset(const std::vector<std::uint8_t>& a,const std::vector<std::uint8_t>& b){
    const auto x=presetTree(a);
    return !x.empty()&&x==presetTree(b);
}
juce::String head(const std::vector<std::uint8_t>& v){
    juce::String text;
    for(std::size_t i=0;i<std::min<std::size_t>(v.size(),24);++i)text+=juce::String::toHexString(int(v[i])).paddedLeft('0',2)+" ";
    return text.trim();
}
struct Restore {
    bool accepted=false;
    std::size_t before=0,after=0,wanted=0;
    double toProject=0,beforeToProject=0;
    juce::String detail;
};
// Lets the plug-in's own timers and posted messages run (some plug-ins apply a restored state a moment later).
void pump(int milliseconds){
    const auto end=juce::Time::getMillisecondCounter()+juce::uint32(milliseconds);
    while(juce::Time::getMillisecondCounter()<end){
      #if JUCE_WINDOWS
        MSG msg{};
        while(PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)){TranslateMessage(&msg);DispatchMessageW(&msg);}
      #endif
        juce::Thread::sleep(15);
    }
}
void dump(const juce::String& name,const std::vector<std::uint8_t>& bytes){
    const auto& trace=live2024::traceFilePath();
    if(trace.empty()||bytes.empty())return;
    std::ofstream out(trace.parent_path()/name.toStdString(),std::ios::binary|std::ios::trunc);
    out.write(reinterpret_cast<const char*>(bytes.data()),std::streamsize(bytes.size()));
}
Restore restoreState(juce::AudioProcessor& plugin,const live2024::Effect& e,double sr,int blockSize,int slotNumber){
    Restore r;
    const auto before=componentState(plugin);
    juce::XmlElement state("VST3PluginState");
    state.createNewChildElement("IComponent")->addTextElement(juce::MemoryBlock(e.component.data(),e.component.size()).toBase64Encoding());
    if(!e.controller.empty())
        state.createNewChildElement("IEditController")->addTextElement(juce::MemoryBlock(e.controller.data(),e.controller.size()).toBase64Encoding());
    juce::MemoryBlock block;
    juce::AudioProcessor::copyXmlToBinary(state,block);
    r.before=before.size();r.wanted=e.component.size();
    r.beforeToProject=likeness(before,e.component);
    auto last=before;
    // Accepted when the plug-in now reports the project's data (or already did), or when its state clearly moved away from
    // its default. A plug-in that ignored the data reports exactly the state it had, which differs from the project's.
    auto judge=[&](const std::vector<std::uint8_t>& after,const juce::String& label){
        last=after;
        r.after=after.size();r.toProject=likeness(after,e.component);
        const bool same=samePreset(after,e.component);
        r.accepted=!after.empty()&&(r.toProject>=.98||r.beforeToProject>=.98||same||after!=before);
        r.detail+=label+": after="+juce::String(int(r.after))+"B likeness(after,project)="+juce::String(r.toProject,3)
            +" changed="+juce::String(after!=before?1:0)+" sameSettings="+juce::String(same?1:0)
            +" -> "+(r.accepted?"accepted":"not accepted")+"\n    ";
    };
    r.detail="before="+juce::String(int(r.before))+"B project="+juce::String(int(r.wanted))+"B likeness(before,project)="
        +juce::String(r.beforeToProject,3)+"\n    project head: "+head(e.component)+"\n    before  head: "+head(before)+"\n    ";
    plugin.setStateInformation(block.getData(),int(block.getSize()));
    judge(componentState(plugin),"first restore");
    // CLA-2A (and possibly others) keep their previous state until their own messages run, or until they are active.
    if(!r.accepted){
        pump(800);
        judge(componentState(plugin),"after letting the plug-in's messages run 0.8 s");
    }
    if(!r.accepted){
        plugin.setRateAndBufferSizeDetails(sr,blockSize);
        plugin.prepareToPlay(sr,blockSize);
        plugin.setStateInformation(block.getData(),int(block.getSize()));
        pump(800);
        judge(componentState(plugin),"restored again after activating the plug-in");
    }
    if(!r.accepted){
        // Keep the bytes so the difference can be examined without running the plug-in again.
        const auto n=juce::String(slotNumber).paddedLeft('0',2);
        dump("HAT-LIVE-2024.slot"+n+".project.bin",e.component);
        dump("HAT-LIVE-2024.slot"+n+".before.bin",before);
        dump("HAT-LIVE-2024.slot"+n+".after.bin",last);
        r.detail+="bytes saved as HAT-LIVE-2024.slot"+n+".*.bin next to this log\n    ";
    }
    return r;
}
// A third-party instance that failed half-way is never destroyed while this process lives: tearing down a
// half-initialised WaveShell class, or unloading the shell between slots, is what ended the previous builds.
void keep(std::unique_ptr<juce::AudioPluginInstance> instance){
    static auto* graveyard=new std::vector<std::unique_ptr<juce::AudioPluginInstance>>();
    if(instance)graveyard->push_back(std::move(instance));
}
juce::String fault(){return juce::String(live2024::lastFault());}
void note(const juce::String& line){live2024::trace(line.toStdString());}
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
            if(live2024::allowedShell(file.getFileName().toLowerCase().toStdString())||name.contains("fabfilterproq3")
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
    return live2024::allowedShell(file.getFileName().toLowerCase().toStdString());
}
juce::Array<juce::File> legacyFiles(const live2024::Effect& e){
    juce::Array<juce::File> files;
   #if JUCE_WINDOWS
    // Restrict legacy loading to known effect filenames, under system-managed
    // plugin folders. The CPR never supplies a filesystem path or a DLL.
    if(e.name!="T-RackS CS"&&e.name!="ArtsAcousticReverb"&&e.name!="Auto-Key")return files;
    auto name=u(e.name.c_str())+".dll";
    const auto root=juce::SystemStats::getEnvironmentVariable("ProgramW6432",
                     juce::SystemStats::getEnvironmentVariable("ProgramFiles",{}));
    for(const auto& folder:{root,juce::SystemStats::getEnvironmentVariable("ProgramFiles(x86)",{})}){
        if(!juce::File::isAbsolutePath(folder)||(folder!=root&&e.name!="ArtsAcousticReverb"))continue;
        auto base=juce::File(folder);
        for(const auto* dir:{"VSTPlugins","Steinberg/VSTPlugins","Common Files/VST2"}){
            auto path=base.getChildFile(dir).getChildFile(name);
            if(path.existsAsFile())files.addIfNotAlreadyThere(path);
            auto dirPath=base.getChildFile(dir);
            if(dirPath.isDirectory())for(const auto& match:dirPath.findChildFiles(juce::File::findFiles,true,name))
                if(match.getFileName().equalsIgnoreCase(name))files.addIfNotAlreadyThere(match);
        }
    }
   #else
    juce::ignoreUnused(e);
   #endif
    return files;
}
std::pair<int,int> stereoOrMono(juce::AudioPluginInstance& p){
    if(p.getBusCount(true)>1||p.getBusCount(false)>1)p.disableNonMainBuses();
    // The plug-in's own default is what the project was saved with (RVox Mono is mono, RVerb Stereo is stereo).
    // Renegotiating it needlessly makes some shells fail, so ask only when the default is unusable.
    {
        const int in=p.getTotalNumInputChannels(),out=p.getTotalNumOutputChannels();
        if(p.getBusCount(true)>0&&p.getBusCount(false)>0&&(in==1||in==2)&&(out==1||out==2))return {in,out};
    }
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
    for(auto& list:chains)for(auto& insert:list)insert.release();
}
bool Live2024Rack::Insert::prepare(double sr,int n){
    keep.setSize(2,std::max(n,1),false,false,true);
    if(legacy)return legacy->prepare(sr,n)&&legacy->inputs()==in&&legacy->outputs()==out;
    if(!plugin)return false;
    plugin->setRateAndBufferSizeDetails(sr,n);
    plugin->prepareToPlay(sr,n);
    return plugin->getTotalNumInputChannels()==in&&plugin->getTotalNumOutputChannels()==out;
}
bool Live2024Rack::Insert::process(juce::AudioBuffer<float>& stereo,int n,juce::MidiBuffer& events){
    if(broken||bypass.get())return true;
    const bool canKeep=keep.getNumSamples()>=n&&stereo.getNumChannels()>=2;
    if(canKeep)for(int c=0;c<2;++c)keep.copyFrom(c,0,stereo,c,0,n);
    if(in==1){
        auto* l=stereo.getWritePointer(0);const auto* r=stereo.getReadPointer(1);
        for(int i=0;i<n;++i)l[i]=.5f*(l[i]+r[i]);
        if(out==2)stereo.clear(1,0,n);
    }
    juce::AudioBuffer<float> view(stereo.getArrayOfWritePointers(),std::max(in,out),n);
    events.clear();
    bool ok=true;
    const bool clean=live2024::guarded([&]{if(plugin)plugin->processBlock(view,events);else ok=legacy->process(view,n);});
    if(!clean){
        // The plug-in crashed on the audio thread. Keep the project alive: skip this plug-in from now on (it is never destroyed,
        // whatever it touched is unusable) and pass the block on as it came in.
        broken=true;
        live2024::trace("AUDIO FAULT slot="+std::to_string(slotNo)+" (plug-in bypassed from now on): "+live2024::lastFault());
        if(canKeep)for(int c=0;c<2;++c)stereo.copyFrom(c,0,keep,c,0,n);
        return true;
    }
    const auto passThrough=[&]{if(canKeep)for(int c=0;c<2;++c)stereo.copyFrom(c,0,keep,c,0,n);};
    if(!ok){
        // A VST2 helper that has exited or a plug-in that refused the block. Live, that costs this one effect, not the project.
        if(strict||!canKeep)return false;
        broken=true;passThrough();
        live2024::trace("AUDIO STOP slot="+std::to_string(slotNo)+" (plug-in bypassed from now on): it stopped answering");
        return true;
    }
    if(out==1)stereo.copyFrom(1,0,stereo,0,0,n);
    bool bad=false;
    for(int c=0;c<2&&!bad;++c)for(int i=0;i<n;++i)
        if(!std::isfinite(stereo.getSample(c,i))||std::abs(stereo.getSample(c,i))>12.f){bad=true;break;}
    if(bad){
        if(strict||!canKeep)return false;
        passThrough();
        if(++badBlocks>=20){
            broken=true;
            live2024::trace("AUDIO STOP slot="+std::to_string(slotNo)+" (plug-in bypassed from now on): unusable sound for 20 blocks in a row");
        }
        return true;
    }
    badBlocks=0;
    return true;
}
std::unique_ptr<Live2024Rack> Live2024Rack::load(const live2024::Profile& p,juce::AudioPluginFormatManager& formats,
                                                double sr,int n,juce::String& report,const std::function<void(int,int,int)>& progress){
    auto rack=std::make_unique<Live2024Rack>();
    const auto files=pluginFiles();
    note("=== load begin: rate="+juce::String(sr)+" block="+juce::String(n)+" candidate plug-in files="+juce::String(files.size()));
    for(const auto& file:files)note("  found "+file.getFullPathName());
    struct Inventory {juce::File file;std::vector<juce::PluginDescription> descriptions;bool scanned=false;};
    std::vector<Inventory> inventory;
    for(const auto& file:files)inventory.push_back({file,{},false});
    juce::StringArray succeeded,missing;
    const auto at=[](const std::string& bus){
        return bus=="MIC"?Mic:bus=="BEAT"?Beat:bus=="VERB"?Verb:bus=="VERB 2"?Plate:bus=="DELAY"?Echo:Master;
    };
    const auto qualifies=[&](Insert& insert,const live2024::Effect& effect){
        struct Strict{Insert& i;explicit Strict(Insert& x):i(x){i.strict=true;}~Strict(){i.strict=false;}} strictTest(insert);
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
        if(insert.broken){note("    signal test: the plug-in crashed while processing -> fail");return false;}
        // Delays, pitch correction and hard gates need not respond to this short tone.
        // For ordinary EQ/compression a silent load is insufficient.
        const bool canBeSilent=at(effect.bus)==Verb||at(effect.bus)==Plate||at(effect.bus)==Echo
            ||effect.name=="NS1 Mono"||effect.name=="Auto-Key"||effect.name=="Auto-Tune Pro"
            ||effect.name=="SoundShifter Pitch Stereo";
        const bool ok=finite&&(canBeSilent||outEnergy>=1.e-10)&&insert.latency()>=0&&insert.latency()<=int(sr*.25);
        note("    signal test: finite="+juce::String(finite?1:0)+" energy="+juce::String(outEnergy,12)
             +" latency="+juce::String(insert.latency())+" silentOk="+juce::String(canBeSilent?1:0)+" -> "+(ok?"pass":"fail"));
        return ok;
    };
    for(const auto& effect:p.effects){
        const int slotIndex=int(rack->slots.size());
        progress(slotIndex,1,0);
        const auto label=u(effect.bus.c_str())+" "+juce::String(effect.slot)+" · "+u(effect.name.c_str());
        note("--- slot "+juce::String(slotIndex+1)+"/20  "+label+"  cid="+juce::String(effect.cid));
        rack->slots.push_back({label});
        auto& ui=rack->slots.back();
        bool loaded=false,seen=false,mismatch=false,shellFile=false;
        juce::String why;
        for(auto& entry:inventory){
            if(!fromFileFor(entry.file,effect))continue;
            std::vector<juce::PluginDescription> exactShell;
            if(id(entry.file.getFileNameWithoutExtension()).startsWith("waveshell")){
                shellFile=true;
                // Shell discovery can initialise every instrument, including ones absent from this project.
                // JUCE's direct creation matches the factory name and UID before initialising a class.
                if(const auto pluginId=live2024::normalisedVst3Id(effect.cid)){
                    juce::PluginDescription desc;
                    desc.fileOrIdentifier=entry.file.getFullPathName();
                    desc.pluginFormatName="VST3";
                    desc.name=desc.descriptiveName=u(effect.name.c_str());
                    desc.uniqueId=*pluginId;
                    desc.deprecatedUid=*pluginId;
                    exactShell.push_back(std::move(desc));
                }else why=u("mã plugin trong project không hợp lệ");
            }else if(!entry.scanned){
                entry.scanned=true;
                juce::OwnedArray<juce::PluginDescription> descriptions;
                note("  scanning "+entry.file.getFileName());
                if(!live2024::guarded([&]{
                    for(int i=0;i<formats.getNumFormats();++i){
                        auto* f=formats.getFormat(i);
                        if(f&&f->getName()=="VST3")f->findAllTypesForFile(descriptions,entry.file.getFullPathName());
                    }
                })){why=u("plugin sập khi quét · ")+fault();note("  CRASH while scanning: "+fault());continue;}
                for(auto* d:descriptions)if(d)entry.descriptions.push_back(*d);
                note("  scan found "+juce::String(int(entry.descriptions.size()))+" class(es)");
            }
            const auto& descriptions=id(entry.file.getFileNameWithoutExtension()).startsWith("waveshell")?exactShell:entry.descriptions;
            for(const auto& description:descriptions){
                const auto x=id(description.name),want=id(u(effect.name.c_str()));
                if(x!=want&&id(description.manufacturerName+description.name)!=want
                    &&!(want.startsWith("fabfilter")&&"fabfilter"+x==want))continue;
                seen=true;juce::String error;
                progress(slotIndex,exactShell.empty()?2:8,0);
                note("  create name='"+description.name+"' uid="+juce::String(description.uniqueId)+" file="+entry.file.getFileName());
                std::unique_ptr<juce::AudioPluginInstance> plugin;
                if(!live2024::guarded([&]{plugin=formats.createPluginInstance(description,sr,n,error);})){
                    why=u("plugin sập khi mở · ")+fault();note("  CRASH in create: "+fault());continue;
                }
                if(!plugin){
                    why=u("không mở được plugin")+(error.isNotEmpty()?" · "+error:juce::String());
                    note("  create failed: "+error);continue;
                }
                note("  created: "+plugin->getName());
                progress(slotIndex,3,0);
                int in=0,out=0;
                if(!live2024::guarded([&]{const auto layout=stereoOrMono(*plugin);in=layout.first;out=layout.second;})){
                    why=u("plugin sập khi chọn kênh vào/ra · ")+fault();note("  CRASH in channel layout: "+fault());
                    keep(std::move(plugin));continue;
                }
                if(in==0){why=u("không chọn được cấu hình kênh");note("  no usable channel layout");keep(std::move(plugin));continue;}
                note("  channels in="+juce::String(in)+" out="+juce::String(out));
                ApplyPreset check(effect);
                if(!live2024::guarded([&]{plugin->getExtensions(check);})){
                    why=u("plugin sập khi đọc/nạp preset · ")+fault();note("  CRASH in preset: "+fault());
                    keep(std::move(plugin));continue;
                }
                note("  preset: state="+juce::String(check.stateBytes)+" bytes, plug-in id='"+juce::String(check.found)
                     +"', same="+juce::String(check.same?1:0)+", loaded="+juce::String(check.loaded?1:0)
                     +", sent="+juce::String(check.presetBytes)+" bytes");
                if(!check.same){
                    mismatch=true;
                    why=check.stateBytes<48?u("plugin không trả được trạng thái để đối chiếu mã"):u("khác mã plugin");
                    keep(std::move(plugin));continue;
                }
                if(!check.loaded){
                    // Strict VST3 load refused (Waves controllers do this); restore the way a DAW does and verify by reading back.
                    note("  strict preset load refused; restoring state through the plug-in's own state call");
                    Restore restored;
                    if(!live2024::guarded([&]{restored=restoreState(*plugin,effect,sr,n,slotIndex+1);})){
                        why=u("plugin sập khi nạp trạng thái · ")+fault();note("  CRASH in state restore: "+fault());
                        keep(std::move(plugin));continue;
                    }
                    note("  state restore: "+restored.detail);
                    if(!restored.accepted){
                        why=u("plugin không nhận preset của project (trạng thái không đổi sau khi nạp)");
                        keep(std::move(plugin));continue;
                    }
                    note("  state restore accepted");
                }
                progress(slotIndex,4,0);
                Insert insert{std::move(plugin),{},in,out};
                insert.slotNo=slotIndex+1;
                bool prepared=false,qualified=false;
                if(!live2024::guarded([&]{
                    prepared=insert.prepare(sr,n);
                    if(prepared){qualified=qualifies(insert,effect);if(qualified)insert.reset();}
                })){
                    why=u("plugin sập khi thử âm thanh · ")+fault();note("  CRASH in signal test: "+fault());
                    keep(std::move(insert.plugin));continue;
                }
                if(!prepared){why=u("plugin không nhận cấu hình âm thanh");note("  prepare failed");keep(std::move(insert.plugin));continue;}
                if(!qualified){why=u("không đạt thử tín hiệu");keep(std::move(insert.plugin));continue;}
                ui.modern=insert.plugin.get();
                if(effect.bus=="MIC"&&effect.name=="Auto-Tune Pro")rack->autoTune=insert.plugin.get();
                rack->chains[at(effect.bus)].push_back(std::move(insert));
                succeeded.add(label);loaded=true;break;
            }
            if(loaded)break;
        }
        if(!loaded)if(const auto bank=live2024::legacyBank(effect)){
            for(const auto& path:legacyFiles(effect)){
                seen=true;
                progress(slotIndex,2,0);
                note("  legacy open "+path.getFullPathName());
                std::unique_ptr<LegacyLiveEffect> legacy;
                if(!live2024::guarded([&]{legacy=LegacyLiveEffect::open(path,*bank,sr,n);})){
                    why=u("plugin VST2 sập khi mở · ")+fault();note("  CRASH in legacy open: "+fault());continue;
                }
                if(!legacy){why=u("không mở được plugin VST2");note("  legacy open failed");continue;}
                const auto in=legacy->inputs(),out=legacy->outputs();
                Insert insert{{},std::move(legacy),in,out};
                insert.slotNo=slotIndex+1;
                // An asynchronous room cannot be clocked by a tight offline loop.
                if(effect.name!="ArtsAcousticReverb"&&!qualifies(insert,effect)){why=u("không đạt thử tín hiệu");continue;}
                if(insert.latency()<0||insert.latency()>int(sr*.25)){why=u("độ trễ plugin không hợp lệ");continue;}
                insert.reset();
                rack->chains[at(effect.bus)].push_back(std::move(insert));
                ui.legacy=rack->chains[at(effect.bus)].back().legacy.get();
                succeeded.add(label+" (legacy)");loaded=true;break;
            }
        }
        progress(slotIndex,4,loaded?1:-1);
        if(!loaded){
            if(why.isEmpty())why=!seen&&shellFile?u("WaveShell có nhưng không dựng được mô tả plugin")
                :!seen&&effect.name!="ArtsAcousticReverb"&&id(u(effect.name.c_str())).startsWith("fabfilter")?u("chưa tìm thấy bản FabFilter tương thích")
                :seen?u("chưa nhận preset hoặc không đạt thử tín hiệu"):u("chưa tìm thấy bản tương thích");
            missing.add(label+" · "+why);
        }
        note("  RESULT: "+juce::String(loaded?"loaded":"FAILED - "+why));
    }
    for(std::size_t i=0;i<3;++i){rack->send[i]=vocal::dbToGain(float(p.micSendDb[i]));rack->fxGain[i]=vocal::dbToGain(float(p.returnDb[i]));}
    rack->micGain=vocal::dbToGain(float(p.micDb));rack->beatGain=vocal::dbToGain(float(p.beatDb));rack->masterGain=vocal::dbToGain(float(p.masterDb));
    rack->checked=missing.isEmpty()&&succeeded.size()==20;
    note("=== load end: "+juce::String(succeeded.size())+"/20 loaded");
    progress(-1,5,0);
    rack->prepare(sr,n);
    if(rack->ready()&&rack->autoTune){progress(10,7,0);rack->songLink=discoverPluginTone(*rack->autoTune);progress(-1,5,0);}
    report=u("HÁT LIVE: ")+juce::String(succeeded.size())+u("/20 ô nhận đúng mã và trạng thái.");
    if(!missing.isEmpty())report+=u("\nChưa bật để tránh sai màu:\n")+missing.joinIntoString("\n");
    else if(!rack->ready())report+=u("\nĐủ plugin nhưng cấu hình âm thanh hoặc độ trễ chưa đạt.");
    else report+=u("\nĐã nạp tuyến riêng MIC, BEAT, 3 FX và MASTER. Tự gửi tone khi plugin công khai đủ Key/Scale.");
    return rack;
}
void Live2024Rack::prepare(double sr,int n){
    maximum=n;rate=sr;phaseDelay=0;masterLatency=0;gainSmoothing=float(1.-std::exp(-1./(.020*sr)));
    voice.setSize(2,n);beatWork.setSize(2,n);result.setSize(2,n);
    for(auto& b:returns)b.setSize(2,n);
    for(auto& a:delay)for(auto& line:a)line.prepare(sr,2.);
    midi.ensureSize(8192);
    if(!checked)return;
    std::array<int,Count> path{};
    for(std::size_t i=0;i<chains.size();++i)for(auto& j:chains[i]){
        if(j.latency()<0||j.latency()>int(sr*.25)){checked=false;return;}
        path[i]+=j.latency();
    }
    latencies={path[Mic],path[Beat],path[Mic]+path[Verb],path[Mic]+path[Plate],path[Mic]+path[Echo]};
    // Reverb already has predelay. Do not delay the dry monitor or beat for a wet return.
    // Live singing: the voice is heard at once. Do not hold it back to match a slow music plug-in (a pitch shifter reports ~157 ms);
    // the singer follows the music they hear, so only a music path that is FASTER than the voice is delayed to line up with it.
    phaseDelay=path[Mic];masterLatency=path[Master];
    if(phaseDelay+masterLatency>int(sr*.5))checked=false;
}
void Live2024Rack::reset(){
    for(auto& a:delay)for(auto& line:a)line.reset();
    for(auto& list:chains)for(auto& insert:list)insert.reset();
}
juce::Result Live2024Rack::sendSongKey(int note,bool minor){
    if(!ready()||!autoTune||!songLink.complete())return juce::Result::fail(u("Auto-Tune của PJ chưa công khai đủ Key/Scale; giữ nguyên tone của dự án."));
    if(note<0)return juce::Result::ok(); // Keep the project setting until the analysis yields a reliable key.
    return applyPluginTone(*autoTune,songLink,note,minor);
}
int Live2024Rack::chainLatency(int bus) const{
    int total=0;
    if(bus>=0&&bus<Count)for(const auto& j:chains[std::size_t(bus)])total+=std::max(0,j.latency());
    return total;
}
void Live2024Rack::refreshLatency(){
    std::array<int,Count> path{};
    for(int i=0;i<Count;++i)path[std::size_t(i)]=chainLatency(i);
    latencies={path[Mic],path[Beat],path[Mic]+path[Verb],path[Mic]+path[Plate],path[Mic]+path[Echo]};
    phaseDelay=path[Mic];masterLatency=path[Master];
}
std::vector<Live2024Rack::InsertInfo> Live2024Rack::describe() const{
    std::vector<InsertInfo> list;
    for(int b=0;b<Count;++b)for(const auto& ins:chains[std::size_t(b)]){
        const int id=ins.slotNo-1;
        if(id<0||std::size_t(id)>=slots.size())continue;
        InsertInfo info;
        info.id=id;info.bus=b;info.bypass=ins.bypass.get()!=0;
        info.broken=ins.broken||(brokenMask.load()&(1u<<id));
        info.legacy=ins.legacy!=nullptr;
        info.editable=slotEditable(id);
        info.name=slots[std::size_t(id)].label;
        list.push_back(std::move(info));
    }
    return list;
}
int Live2024Rack::addPlugin(const juce::PluginDescription& description,juce::AudioPluginFormatManager& formats,int busIndex,int position,
                            double sr,int n,std::mutex& structure,juce::String& error){
    if(busIndex<0||busIndex>=Count){error=u("Đường tiếng không hợp lệ");return -1;}
    int id=-1;
    for(std::size_t i=20;i<slots.size();++i)if(slots[i].dead){id=int(i);break;}
    if(id<0){
        if(slots.size()>=std::size_t(maxSlots)){error=u("Đã đủ số plugin tối đa của rack");return -1;}
        id=int(slots.size());
    }
    note("=== add plug-in '"+description.name+"' to bus "+juce::String(busIndex)+" as id "+juce::String(id));
    std::unique_ptr<juce::AudioPluginInstance> plugin;
    if(!live2024::guarded([&]{plugin=formats.createPluginInstance(description,sr,n,error);})){
        error=u("Plugin sập khi mở · ")+fault();note("  CRASH in create: "+fault());return -1;
    }
    if(!plugin){if(error.isEmpty())error=u("Không mở được plugin");note("  create failed: "+error);return -1;}
    int in=0,out=0;
    if(!live2024::guarded([&]{const auto layout=stereoOrMono(*plugin);in=layout.first;out=layout.second;})){
        error=u("Plugin sập khi chọn kênh vào/ra · ")+fault();note("  CRASH in channel layout: "+fault());
        keep(std::move(plugin));return -1;
    }
    if(in==0){error=u("Plugin không có cấu hình kênh dùng được");keep(std::move(plugin));return -1;}
    Insert insert{std::move(plugin),{},in,out};
    insert.slotNo=id+1;
    bool prepared=false;
    if(!live2024::guarded([&]{prepared=insert.prepare(sr,n);if(prepared)insert.reset();})){
        error=u("Plugin sập khi chuẩn bị âm thanh · ")+fault();note("  CRASH in prepare: "+fault());
        keep(std::move(insert.plugin));return -1;
    }
    if(!prepared){error=u("Plugin không nhận cấu hình âm thanh của PJ");keep(std::move(insert.plugin));return -1;}
    if(insert.latency()<0||chainLatency(busIndex)+insert.latency()>int(sr*.25)){
        error=u("Plugin này trễ quá nhiều cho hát live");keep(std::move(insert.plugin));return -1;
    }
    auto label=description.name;
    if(description.manufacturerName.isNotEmpty())label+=" · "+description.manufacturerName;
    {
        std::lock_guard<std::mutex> lock(structure);
        auto& chain=chains[std::size_t(busIndex)];
        const int at=position<0?int(chain.size()):std::clamp(position,0,int(chain.size()));
        auto* raw=insert.plugin.get();
        chain.insert(chain.begin()+at,std::move(insert));
        if(std::size_t(id)==slots.size())slots.push_back({label,raw,nullptr,false});
        else slots[std::size_t(id)]={label,raw,nullptr,false};
        brokenMask.fetch_and(~(1u<<id));
        refreshLatency();
    }
    note("  added: id="+juce::String(id)+" latency="+juce::String(chainLatency(busIndex)));
    return id;
}
bool Live2024Rack::removeInsert(int id,std::mutex& structure){
    if(id<0||std::size_t(id)>=slots.size()||slots[std::size_t(id)].dead)return false;
    static auto* graveyard=new std::vector<Insert>();
    Insert* gone=nullptr;
    {
        std::lock_guard<std::mutex> lock(structure);
        for(auto& chain:chains){
            for(auto it=chain.begin();it!=chain.end();++it){
                if(it->slotNo!=id+1)continue;
                if(it->plugin&&it->plugin.get()==autoTune)autoTune=nullptr;
                graveyard->push_back(std::move(*it));
                chain.erase(it);
                gone=&graveyard->back();
                break;
            }
            if(gone)break;
        }
        if(!gone)return false;
        auto& slot=slots[std::size_t(id)];
        slot.modern=nullptr;slot.legacy=nullptr;slot.dead=true;slot.label={};
        refreshLatency();
    }
    live2024::guarded([&]{gone->release();});
    note("=== removed id "+juce::String(id));
    return true;
}
bool Live2024Rack::moveInsert(int id,int position,std::mutex& structure){
    std::lock_guard<std::mutex> lock(structure);
    for(auto& chain:chains){
        for(std::size_t from=0;from<chain.size();++from){
            if(chain[from].slotNo!=id+1)continue;
            const auto to=std::size_t(std::clamp(position,0,int(chain.size())-1));
            if(to==from)return true;
            if(from<to)std::rotate(chain.begin()+std::ptrdiff_t(from),chain.begin()+std::ptrdiff_t(from)+1,chain.begin()+std::ptrdiff_t(to)+1);
            else std::rotate(chain.begin()+std::ptrdiff_t(to),chain.begin()+std::ptrdiff_t(from),chain.begin()+std::ptrdiff_t(from)+1);
            return true;
        }
    }
    return false;
}
bool Live2024Rack::setBypass(int id,bool on){
    for(auto& chain:chains)for(auto& ins:chain)if(ins.slotNo==id+1){ins.bypass.set(on?1:0);return true;}
    return false;
}
juce::StringArray Live2024Rack::slotLabels()const{
    juce::StringArray out;
    for(const auto& slot:slots)out.add(slot.label+(slot.modern||slot.legacy?u(" · Đã nạp"):u(" · Chưa nạp")));
    return out;
}
bool Live2024Rack::slotEditable(int i)const{
    if(i<0||std::size_t(i)>=slots.size())return false;
    const auto& s=slots[std::size_t(i)];
    return s.modern||(s.legacy&&s.legacy->hasEditor());
}
bool Live2024Rack::exportSlot(int i,juce::MemoryBlock& packed){
    if(i<0||std::size_t(i)>=slots.size()||(brokenMask.load()&(1u<<i)))return false;
    auto* plugin=slots[std::size_t(i)].modern;
    if(!plugin)return false;
    juce::MemoryBlock state;juce::String xml;
    const bool clean=live2024::guarded([&]{
        juce::PluginDescription description;
        plugin->fillInPluginDescription(description);
        if(const auto element=description.createXml())xml=element->toString();
        plugin->getStateInformation(state);
    });
    if(!clean){note("  EXPORT FAULT slot "+juce::String(i+1)+": "+fault());return false;}
    if(xml.isEmpty()||state.getSize()==0)return false;
    const auto text=xml.toStdString();
    const auto length=std::uint32_t(text.size());
    packed.setSize(0);
    packed.append(&length,sizeof(length));
    packed.append(text.data(),text.size());
    packed.append(state.getData(),state.getSize());
    return true;
}
bool Live2024Rack::importSlot(int i,const void* data,std::size_t size){
    if(i<0||std::size_t(i)>=slots.size()||(brokenMask.load()&(1u<<i))||!data||!size)return false;
    auto* plugin=slots[std::size_t(i)].modern;
    if(!plugin)return false;
    const bool clean=live2024::guarded([&]{plugin->setStateInformation(data,int(size));});
    if(!clean)note("  IMPORT FAULT slot "+juce::String(i+1)+": "+fault());
    return clean;
}
std::unique_ptr<juce::Component> Live2024Rack::slotEditor(int i){
    if(!slotEditable(i))return {};
    auto& s=slots[std::size_t(i)];
    if(s.legacy)return s.legacy->createEditor();
    if(auto* editor=s.modern->createEditorIfNeeded())return std::unique_ptr<juce::Component>(editor);
    return std::make_unique<juce::GenericAudioProcessorEditor>(*s.modern);
}
bool Live2024Rack::run(Bus b,juce::AudioBuffer<float>& z,int n){
    for(auto& ins:chains[b]){
        if(!ins.process(z,n,midi))return false;
        if(ins.broken&&ins.slotNo>0)brokenMask.fetch_or(1u<<(ins.slotNo-1));
    }
    return true;
}
void Live2024Rack::render(const float* mic,bool monitoring,float phoneGain,float balance,const juce::AudioBuffer<float>& beat,
                         float* const* output,int channels,int n){
    if(!checked||n<=0||n>maximum)return;
    auto fail=[this]{checked=false;micPeak=0;mixPeak=0;fxPeak=0;beatPeak=0;verbPeak=0;platePeak=0;echoPeak=0;};
    micPeak=0;mixPeak=0;fxPeak=0;beatPeak=0;verbPeak=0;platePeak=0;echoPeak=0;
    for(int c=0;c<2;++c)for(int i=0;i<n;++i){
        const float x=mic&&monitoring&&std::isfinite(mic[i])?mic[i]*.70710678f:0.f;
        voice.setSample(c,i,x);beatWork.setSample(c,i,beat.getSample(c,i));
    }
    if(!run(Mic,voice,n)||!run(Beat,beatWork,n)){fail();return;}
    for(int c=0;c<2;++c){
        voice.applyGain(c,0,n,micGain*phoneGain);
        for(std::size_t j=0;j<3;++j)returns[j].copyFrom(c,0,voice.getReadPointer(c),n,send[j]);
    }
    for(std::size_t j=0;j<3;++j){
        if(!run(static_cast<Bus>(Verb+j),returns[j],n)){fail();return;}
        returns[j].applyGain(0,n,fxGain[j]);
    }
    verbPeak=returns[0].getMagnitude(0,n);platePeak=returns[1].getMagnitude(0,n);echoPeak=returns[2].getMagnitude(0,n);
    const auto align=[&](int path,int c,float x){
        auto& d=delay[path][c];const auto lag=phaseDelay-latencies[path];
        const float y=lag>0?d.tap(static_cast<std::size_t>(lag)):x;
        d.push(x);return y;
    };
    float p=0,w=0,b=0;
    for(int i=0;i<n;++i){
      backingMix+=(balance-backingMix)*gainSmoothing;
      for(int c=0;c<2;++c){
        const auto v=align(0,c,voice.getSample(c,i));
        const auto m=align(1,c,beatWork.getSample(c,i)*beatGain*backingMix);
        float f=0;for(int j=0;j<3;++j)f+=align(j+2,c,returns[j].getSample(c,i));
        p=std::max(p,std::abs(v));w=std::max(w,std::abs(f));b=std::max(b,std::abs(m));
        result.setSample(c,i,m+v+f);
      }
    }
    if(!run(Master,result,n)){fail();return;}
    float max=0;
    for(int c=0;c<2;++c)for(int i=0;i<n;++i){
        const float sample=std::clamp(result.getSample(c,i)*masterGain,-.995f,.995f);
        if(c<channels&&output[c])output[c][i]=sample;max=std::max(max,std::abs(sample));
    }
    micPeak=p;fxPeak=w;mixPeak=max;beatPeak=b;
}
