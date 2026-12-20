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
struct SlotEditors::Entry {
    unsigned host=0;int slot=0;
    std::unique_ptr<juce::AudioPluginInstance> plugin;
    std::unique_ptr<SlotWindow> window;
    juce::MemoryBlock sent,seen;   // sent: the last state handed to the live plug-in; seen: the state at the previous look
    double changedAt=0;
    bool flush=false,dead=false;
};
SlotEditors::SlotEditors(juce::AudioPluginFormatManager& f,Live l,Live p,std::function<void(const juce::String&)> s)
    :formats(f),live(std::move(l)),parked(std::move(p)),message(std::move(s)){}
SlotEditors::~SlotEditors(){
    stopTimer();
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
    waiting={host.id(),slot,juce::Time::getMillisecondCounterHiRes()+6000,rate,block};
    say(u("Đang lấy cấu hình ô ")+juce::String(slot+1)+u(" từ PJ…"));
    startTimer(40);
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
    if(e.plugin)plugGrave().push_back(std::move(e.plugin));
    if(why.isNotEmpty())say(why);
}
void SlotEditors::build(ProjectHost& host,int slot,const juce::MemoryBlock& packed,double rate,int block){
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
    say(entry->plugin->getName()+u(": đã mở bảng. Chỉnh ở đây sẽ áp vào PJ sau một lúc."));
    entries.push_back(std::move(entry));
}
void SlotEditors::sync(Entry& e){
    auto* host=hostFor(e.host);
    if(!host||!host->ready()){retire(e,{});return;}
    if(!e.window->isVisible()&&!e.flush)return;
    juce::MemoryBlock now;
    if(!live2024::guarded([&]{e.plugin->getStateInformation(now);})){
        live2024::trace("SLOT WINDOW FAULT slot="+std::to_string(e.slot+1)+" while reading state: "+live2024::lastFault());
        retire(e,u("Plugin ô ")+juce::String(e.slot+1)+u(" sập khi đọc cấu hình; bảng đã đóng, PJ vẫn chạy."));return;
    }
    const bool flush=e.flush;e.flush=false;
    if(now.getSize()==0||now==e.sent){e.changedAt=0;e.seen=now;return;}
    const auto t=juce::Time::getMillisecondCounterHiRes();
    if(e.changedAt==0)e.changedAt=t;
    const bool settled=(now==e.seen);
    e.seen=now;
    if(settled||flush||t-e.changedAt>1500){
        if(host->sendState(e.slot,now.getData(),now.getSize())){e.sent=now;e.changedAt=0;if(edited)edited(e.slot);}
    }
}
void SlotEditors::timerCallback(){
    if(waiting.slot>=0){
        auto* host=hostFor(waiting.host);
        if(!host){waiting={};}
        else{
            juce::MemoryBlock packed;
            const int got=host->pollState(packed);
            if(got==1){const auto w=waiting;waiting={};build(*host,w.slot,packed,w.rate,w.block);}
            else if(got<0){
                const int slot=waiting.slot;waiting={};
                say(u("Ô này không lấy được cấu hình để mở riêng; mở bảng ngay trong PJ."));
                host->show(slot);
            }else if(juce::Time::getMillisecondCounterHiRes()>waiting.deadline){
                waiting={};say(u("PJ không trả lời kịp. Thử bấm lại."));
            }
        }
    }
    if(++ticks%6==0)
        for(auto& e:entries)if(!e->dead)sync(*e);
    bool any=waiting.slot>=0;
    for(auto& e:entries)if(!e->dead)any=true;
    if(!any)stopTimer();
}
