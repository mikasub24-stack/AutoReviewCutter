#include "SlotEditors.h"
#include "Live2024Guard.h"
#include <cstring>

namespace {
// Anything a third-party plug-in touched is leaked, never destroyed: tearing it down is where it crashes.
std::vector<std::unique_ptr<juce::AudioPluginInstance>>& plugGrave(){static auto* g=new std::vector<std::unique_ptr<juce::AudioPluginInstance>>();return *g;}
std::vector<std::unique_ptr<juce::Component>>& windowGrave(){static auto* g=new std::vector<std::unique_ptr<juce::Component>>();return *g;}
juce::String u(const char* text){return juce::String::fromUTF8(text);}
class SlotWindow final:public juce::DocumentWindow {
public:
    SlotWindow(const juce::String& title,juce::Component* editor):DocumentWindow(title,juce::Colours::darkgrey,closeButton){
        setUsingNativeTitleBar(true);
        const int w=editor->getWidth(),h=editor->getHeight();
        setContentOwned(editor,true);
        centreWithSize(w,h);
        setAlwaysOnTop(true);   // never sinks behind the main window or the browser
        setVisible(true);toFront(true);
        juce::Process::makeForegroundProcess();
        juce::Timer::callAfterDelay(200,[safe=juce::Component::SafePointer<juce::Component>(this)]{if(safe){safe->setAlwaysOnTop(true);safe->toFront(true);}});
    }
    void closeButtonPressed() override{setVisible(false);if(onHide)onHide();}
    std::function<void()> onHide;
};
}
void MicTap::push(const float* mic,int n) noexcept{
    if(!wanted.load(std::memory_order_relaxed)||!mic||n<=0)return;
    const auto to=fifo.write(juce::jmin(n,fifo.getFreeSpace()));
    if(to.blockSize1>0)std::copy_n(mic,to.blockSize1,ring.begin()+to.startIndex1);
    if(to.blockSize2>0)std::copy_n(mic+to.blockSize1,to.blockSize2,ring.begin()+to.startIndex2);
}
bool MicTap::pull(float* out,int n) noexcept{
    if(n<=0||fifo.getNumReady()<n)return false;
    const auto from=fifo.read(n);
    if(from.blockSize1>0)std::copy_n(ring.begin()+from.startIndex1,from.blockSize1,out);
    if(from.blockSize2>0)std::copy_n(ring.begin()+from.startIndex2,from.blockSize2,out+from.blockSize1);
    return true;
}
void MicTap::keepOnly(int newest) noexcept{
    const int old=fifo.getNumReady()-newest;
    if(old>0)fifo.read(old);
}
struct SlotEditors::Entry final:juce::AudioProcessorListener {
    unsigned host=0;int slot=0;
    std::unique_ptr<juce::AudioPluginInstance> plugin;
    std::unique_ptr<SlotWindow> window;
    juce::MemoryBlock sent,seen;   // sent: the last state handed to the live plug-in; seen: the state at the previous look
    double changedAt=0;
    bool flush=false,dead=false;
    PluginToneLink link;
    juce::AudioBuffer<float> audio;
    juce::MidiBuffer midi;
    int block=480;
    bool deaf=false;                          // processing crashed once: the window still edits, it just no longer moves
    std::atomic<bool> touched{false},quiet{false};   // touched: the user changed something; quiet: the change is our own
    void note(){if(!quiet.load())touched=true;}
    void audioProcessorParameterChanged(juce::AudioProcessor*,int,float) override{note();}
    void audioProcessorChanged(juce::AudioProcessor*,const ChangeDetails&) override{note();}
    void audioProcessorParameterChangeGestureBegin(juce::AudioProcessor*,int) override{note();}
};
SlotEditors::SlotEditors(juce::AudioPluginFormatManager& f,MicTap& t,Live l,Live p,std::function<void(const juce::String&)> s)
    :formats(f),tap(t),live(std::move(l)),parked(std::move(p)),message(std::move(s)){}
SlotEditors::~SlotEditors(){
    stopTimer();tap.wanted=false;
    for(auto& e:entries)if(!e->dead)retire(*e,{});
}
ProjectHost* SlotEditors::hostFor(unsigned id) const{
    if(live)if(auto* h=live();h&&h->id()==id)return h;
    if(parked)if(auto* h=parked();h&&h->id()==id)return h;
    return nullptr;
}
bool SlotEditors::open(ProjectHost& host,int slot,double rate,int block){
    for(auto& e:entries)if(!e->dead&&e->host==host.id()&&e->slot==slot){
        live2024::guarded([&]{e->window->setVisible(true);e->window->toFront(true);});
        return true;
    }
    if(waiting.slot>=0){say(u("Đang mở một bảng plugin, đợi một chút."));return true;}
    if(host.exportBusy()){say(u("PJ đang bận lấy cấu hình plugin khác, bấm lại sau một chút."));return true;}
    if(!host.requestState(slot))return false;
    waiting={host.id(),slot,juce::Time::getMillisecondCounterHiRes()+6000,rate,block,keySerial};
    say(u("Đang lấy cấu hình ô ")+juce::String(slot+1)+u(" từ PJ…"));
    startTimer(20);
    return true;
}
void SlotEditors::closeSlot(unsigned hostId,int slot){
    for(auto& e:entries)if(!e->dead&&e->host==hostId&&e->slot==slot)retire(*e,{});
}
void SlotEditors::retire(Entry& e,const juce::String& why){
    e.dead=true;
    if(e.window){
        auto* raw=e.window.release();
        live2024::guarded([&]{raw->onHide=nullptr;raw->setVisible(false);});
        windowGrave().emplace_back(raw);
    }
    if(e.plugin){e.plugin->removeListener(&e);plugGrave().push_back(std::move(e.plugin));}
    if(why.isNotEmpty())say(why);
}
void SlotEditors::process(Entry& e,const float* mic,int n){
    if(e.deaf||!e.plugin||n<=0||n>e.audio.getNumSamples())return;
    juce::AudioBuffer<float> view(e.audio.getArrayOfWritePointers(),e.audio.getNumChannels(),n);
    view.clear();
    // The same level as the live rack gives its MIC chain. A silent block still hands knob changes to the plug-in.
    if(mic)for(int c=0;c<juce::jmin(2,e.plugin->getMainBusNumInputChannels(),view.getNumChannels());++c)view.copyFrom(c,0,mic,n,.70710678f);
    e.quiet=true;
    const bool clean=live2024::guarded([&]{juce::ScopedNoDenormals noDenormals;e.midi.clear();e.plugin->processBlock(view,e.midi);});
    e.quiet=false;
    if(!clean){
        e.deaf=true;
        live2024::trace("SLOT WINDOW FAULT slot="+std::to_string(e.slot+1)+" while processing: "+live2024::lastFault());
        say(u("Bảng ô ")+juce::String(e.slot+1)+u(" không chạy được đồng hồ; tiếng thật trong PJ không bị ảnh hưởng."));
    }
}
void SlotEditors::pump(){
    std::vector<Entry*> shown;
    int chunk=4096;
    for(auto& e:entries)if(!e->dead&&!e->deaf&&e->window->isVisible()){shown.push_back(e.get());chunk=juce::jmin(chunk,e->block);}
    tap.wanted=!shown.empty();
    if(shown.empty()||chunk<=0)return;
    heard.resize(std::size_t(chunk));
    tap.keepOnly(juce::jmax(4800,chunk));
    bool any=false;
    // Bounded: a plug-in slower than real time must not keep the window thread in this loop.
    for(int round=0;round<=9600/chunk&&tap.pull(heard.data(),chunk);++round){
        any=true;
        for(auto* e:shown)process(*e,heard.data(),chunk);
    }
    if(!any)for(auto* e:shown)if(e->touched.load())process(*e,nullptr,chunk);   // microphone off: knobs still have to arrive
}
void SlotEditors::applyKey(Entry& e){
    if(keyTonic<0||e.host!=keyHost||!e.link.complete())return;
    bool written=false;
    e.quiet=true;
    const bool clean=live2024::guarded([&]{written=applyPluginTone(*e.plugin,e.link,keyTonic,keyMinor).wasOk();});
    e.quiet=false;
    if(!clean||!written)return;
    process(e,nullptr,e.block);
    // The live plug-in already has this key from the project host, so it is not an edit to send back.
    if(!e.touched.load()){
        e.quiet=true;
        live2024::guarded([&]{e.plugin->getStateInformation(e.sent);});
        e.quiet=false;
        e.seen=e.sent;e.changedAt=0;
    }
}
void SlotEditors::followKey(unsigned hostId,int tonic,bool minor){
    keyHost=hostId;keyTonic=tonic;keyMinor=minor;++keySerial;
    for(auto& e:entries)if(!e->dead)applyKey(*e);
}
void SlotEditors::build(ProjectHost& host,const Waiting& request,const juce::MemoryBlock& packed){
    const int slot=request.slot,block=request.block;
    const double rate=request.rate;
    const auto* bytes=static_cast<const std::uint8_t*>(packed.getData());
    std::uint32_t xmlLength=0;
    if(packed.getSize()<4||(std::memcpy(&xmlLength,bytes,4),std::size_t(xmlLength)+4>=packed.getSize())){
        say(u("PJ trả về cấu hình plugin không hợp lệ."));return;
    }
    const auto xml=juce::parseXML(juce::String::fromUTF8(reinterpret_cast<const char*>(bytes+4),int(xmlLength)));
    juce::PluginDescription description;
    if(!xml||!description.loadFromXml(*xml)){say(u("Không đọc được thông tin plugin của ô này."));return;}
    const auto* state=bytes+4+xmlLength;
    const auto stateSize=packed.getSize()-4-xmlLength;
    auto entry=std::make_unique<Entry>();
    entry->host=host.id();entry->slot=slot;
    juce::String error;
    live2024::guarded([&]{entry->plugin=formats.createPluginInstance(description,rate,block,error);});
    if(!entry->plugin){say(u("Không nạp được plugin để mở bảng: ")+(error.isNotEmpty()?error:juce::String(live2024::lastFault())));return;}
    juce::Component* editor=nullptr;
    const bool ready=live2024::guarded([&]{
        entry->plugin->setRateAndBufferSizeDetails(rate,block);
        entry->plugin->prepareToPlay(rate,block);
        entry->plugin->setStateInformation(state,int(stateSize));
        entry->block=juce::jlimit(16,4096,block);
        entry->audio.setSize(juce::jmax(2,entry->plugin->getTotalNumInputChannels(),entry->plugin->getTotalNumOutputChannels()),entry->block);
        // Only the project's own Auto-Tune is given the song key, so only its window follows it.
        if(slot<20&&entry->plugin->getName().containsIgnoreCase("Auto-Tune"))entry->link=discoverPluginTone(*entry->plugin);
        editor=entry->plugin->createEditorIfNeeded();
        if(!editor)editor=new juce::GenericAudioProcessorEditor(*entry->plugin);
        entry->window=std::make_unique<SlotWindow>(entry->plugin->getName()+u(" · ô ")+juce::String(slot+1),editor);
    });
    if(!ready||!entry->window){
        const auto fault=juce::String(live2024::lastFault());
        live2024::trace("SLOT WINDOW FAULT slot="+std::to_string(slot+1)+": "+fault.toStdString());
        retire(*entry,u("Plugin này sập khi mở bảng (")+fault+u("). PJ vẫn chạy bình thường."));
        return;
    }
    auto* raw=entry.get();
    entry->window->onHide=[this,raw]{raw->flush=true;};
    live2024::guarded([&]{entry->plugin->getStateInformation(entry->sent);});
    entry->seen=entry->sent;
    entry->plugin->addListener(entry.get());
    say(entry->plugin->getName()+u(": đã mở bảng. Đồng hồ chạy theo mic; chỉnh ở đây sẽ áp vào PJ sau một lúc."));
    entries.push_back(std::move(entry));
    if(request.keySerial!=keySerial)applyKey(*entries.back());   // the key changed while the state was on its way
}
void SlotEditors::sync(Entry& e){
    auto* host=hostFor(e.host);
    if(!host||!host->ready()){retire(e,{});return;}
    if(!e.window->isVisible()&&!e.flush)return;
    if(e.flush)process(e,nullptr,e.block);   // a closed window is no longer fed: hand over its last knob changes
    juce::MemoryBlock now;
    e.quiet=true;
    const bool read=live2024::guarded([&]{e.plugin->getStateInformation(now);});
    e.quiet=false;
    if(!read){
        live2024::trace("SLOT WINDOW FAULT slot="+std::to_string(e.slot+1)+" while reading state: "+live2024::lastFault());
        retire(e,u("Plugin ô ")+juce::String(e.slot+1)+u(" sập khi đọc cấu hình; bảng đã đóng, PJ vẫn chạy."));return;
    }
    const bool flush=e.flush;e.flush=false;
    // A running plug-in also changes its own state; only what the user did goes back (and whatever is left when the window closes).
    if(now.getSize()==0||now==e.sent||(!flush&&!e.touched.load())){e.changedAt=0;e.seen=now;return;}
    const auto t=juce::Time::getMillisecondCounterHiRes();
    if(e.changedAt==0)e.changedAt=t;
    const bool settled=(now==e.seen);
    e.seen=now;
    if(settled||flush||t-e.changedAt>1500){
        if(host->sendState(e.slot,now.getData(),now.getSize())){e.sent=now;e.changedAt=0;e.touched=false;if(edited)edited(e.slot);}
        else if(flush)e.flush=true;
    }
}
void SlotEditors::timerCallback(){
    if(waiting.slot>=0){
        auto* host=hostFor(waiting.host);
        if(!host){waiting={};}
        else{
            juce::MemoryBlock packed;
            const int got=host->pollState(packed);
            if(got==1){const auto w=waiting;waiting={};build(*host,w,packed);}
            else if(got<0){
                const int slot=waiting.slot;waiting={};
                say(u("Ô này không lấy được cấu hình để mở riêng; mở bảng ngay trong PJ."));
                host->show(slot);
            }else if(juce::Time::getMillisecondCounterHiRes()>waiting.deadline){
                waiting={};say(u("PJ không trả lời kịp. Thử bấm lại."));
            }
        }
    }
    pump();
    if(++ticks%12==0)
        for(auto& e:entries)if(!e->dead)sync(*e);
    bool any=waiting.slot>=0;
    for(auto& e:entries)if(!e->dead)any=true;
    if(!any){tap.wanted=false;stopTimer();}
}
