#include "ProjectHost.h"
#include "Pitch.h"
#include "Live2024Guard.h"
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <thread>
#include <mutex>
#include <cstring>
#include <cmath>

namespace {
using String=juce::String;
String tr(const char* s){return String::fromUTF8(s);}
constexpr int capacity=12,limit=8192,stateLimit=512*1024;
struct Packet {
    int n,monitor;
    float gain,balance,voicePeak,wetPeak,masterPeak,beatPeak,verbPeak,platePeak,echoPeak;
    float mic[limit],music[2][limit],output[2][limit];
};
struct TableEntry {LONG id,bus,flags;char name[96];};
struct Shared {
    int block,fixture,delay;
    double rate;
    wchar_t path[4096];
    volatile LONG stop,phase,slot,done,good,bad,editable,stage,faulted;
    volatile LONG submitted,completed,reset,editor,key,ack;
    // The main process opens a plug-in's window on a second instance: it asks for a slot's state (exportReq), the project host answers in
    // stateOut and counts exportSeq; edits travel back through stateIn and importSeq.
    volatile LONG exportReq,exportSeq,exportSize,importSeq,importSlot,importSize,importDone;
    // The rack as it is now (the project host publishes it after every change; tableSeq is odd while it is being written), and one
    // command at a time from the main process: add / remove / bypass / move an insert while the project plays.
    volatile LONG tableSeq,tableCount;
    TableEntry table[32];
    volatile LONG cmdSeq,cmdDone,cmdKind,cmdA,cmdB,cmdSize,cmdResult;
    char cmdError[256],cmdData[8192];
    char error[4096];
    char stateOut[stateLimit],stateIn[stateLimit];
    Packet queue[capacity];
};
LONG get(volatile LONG& src){return InterlockedCompareExchange(&src,0,0);}
void put(volatile LONG& dst,LONG value){InterlockedExchange(&dst,value);}
String name(int i){
    if(i<0||i>=20)return {};
    auto& x=live2024::layout[size_t(i)];
    return String(x.bus.data())+" "+String(x.slot)+"  "+String(x.name.data());
}
String step(int stage){
    switch(stage){
        case 1:return tr("Tìm plugin");
        case 2:return tr("Mở plugin");
        case 3:return tr("Đọc preset");
        case 4:return tr("Thử âm thanh");
        case 5:return tr("Ghép đường tiếng");
        case 6:return tr("Mở bảng chỉnh");
        case 7:return tr("Gửi tông");
        case 8:return tr("WaveShell1 V10");
        default:return tr("Đọc project");
    }
}
// The crash, or the reason a slot failed, as written by the plug-in process one line at a time.
String traceTail(const juce::File& file){
    if(!file.existsAsFile()||file.getSize()>8*1024*1024)return {};
    auto lines=juce::StringArray::fromLines(file.loadFileAsString());
    lines.removeEmptyStrings();
    juce::StringArray out;
    for(const auto& line:lines)
        if(line.contains("RESULT:")||line.contains("CRASH")||line.contains("FAULT")||line.contains("=== load"))out.add(line.trim());
    for(int i=std::max(0,lines.size()-6);i<lines.size();++i)out.add("... "+lines[i].trim());
    return out.joinIntoString("\n");
}
struct Panel final:juce::DocumentWindow {
    Panel(String title,std::unique_ptr<juce::Component> c):DocumentWindow(title,juce::Colours::darkgrey,closeButton){
        setUsingNativeTitleBar(true);
        const int w=c->getWidth(),h=c->getHeight();
        setContentOwned(c.release(),true);centreWithSize(w,h);setVisible(true);toFront(true);
    }
    void closeButtonPressed() override {setVisible(false);}
};
void audio(Shared& s,HANDLE work,Live2024Rack* rack,std::mutex& uiLock){
    live2024::threadTag()="audio";
    SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_HIGHEST);
    juce::ScopedNoDenormals noDenormals;
    while(!get(s.stop)){
        WaitForSingleObject(work,100);
        if(get(s.stop))break;
        if(InterlockedExchange(&s.reset,0)&&rack)rack->reset();
        while(!get(s.stop)&&get(s.completed)!=get(s.submitted)){
            auto& b=s.queue[uint32_t(get(s.completed))%capacity];
            if(b.n<1||b.n>s.block){put(s.phase,-2);return;}
            float* out[]={b.output[0],b.output[1]};
            float* in[]={b.music[0],b.music[1]};
            juce::AudioBuffer<float> beat(in,2,b.n);
            std::unique_lock<std::mutex> editorBusy(uiLock,std::try_to_lock);
            if(rack&&!editorBusy.owns_lock()){   // a plug-in window is being opened or closed: stay silent for these few blocks instead of processing at the same time
                for(int c=0;c<2;++c)for(int i=0;i<b.n;++i)out[c][i]=0.f;
                b.voicePeak=b.wetPeak=b.masterPeak=b.beatPeak=b.verbPeak=b.platePeak=b.echoPeak=0.f;
            }else if(rack){
                rack->render(b.mic,b.monitor!=0,b.gain,b.balance,beat,out,2,b.n);
                if(!rack->ready()){put(s.phase,-2);return;}
                b.voicePeak=rack->micPeak.load();b.wetPeak=rack->fxPeak.load();b.masterPeak=rack->mixPeak.load();
                b.beatPeak=rack->beatPeak.load();b.verbPeak=rack->verbPeak.load();b.platePeak=rack->platePeak.load();b.echoPeak=rack->echoPeak.load();
            }else{
                for(int c=0;c<2;++c)for(int i=0;i<b.n;++i)
                    out[c][i]=(b.monitor?b.mic[i]*b.gain:0.f)+in[c][i]*b.balance;
            }
            InterlockedIncrement(&s.completed);
        }
    }
}
int worker(Shared& s,HANDLE work){
    live2024::threadTag()="ui";
    if(s.block<16||s.block>limit||!std::isfinite(s.rate)||s.rate<8000||s.rate>384000||s.path[4095])return 4;
    juce::ScopedJuceInitialiser_GUI gui;
    juce::AudioPluginFormatManager formats;
    formats.addDefaultFormats();
    std::unique_ptr<Live2024Rack> rack;
    auto progress=[&](int i,int stage,int status){
        put(s.slot,i);put(s.stage,stage);
        live2024::trace("  step slot="+std::to_string(i+1)+" stage="+std::to_string(stage)+" status="+std::to_string(status));
        if(status&&i>=0&&i<20){
            if(status>0)InterlockedOr(&s.good,1<<i);
            else InterlockedOr(&s.bad,1<<i);
            put(s.done,i+1);
        }
    };
    if(s.fixture==1){
        progress(0,4,1);progress(1,2,0);
        ExitProcess(71);
    }else if(s.fixture==2){
        for(int i=0;i<20;++i)progress(i,4,1);
    }else{
        juce::MemoryBlock bytes;
        juce::File file{String(s.path)};
        live2024::setTraceFile(std::filesystem::path(file.getSiblingFile(file.getFileNameWithoutExtension()+".trace.log")
                                   .getFullPathName().toWideCharPointer()),true);
        live2024::trace("plug-in process started, pid="+std::to_string(int(GetCurrentProcessId())));
        if(file.getSize()<=0||file.getSize()>64*1024*1024||!file.loadFileAsData(bytes))return 5;
        auto profile=live2024::parse(std::span(static_cast<const uint8_t*>(bytes.getData()),bytes.getSize()));
        if(!profile)return 6;
        String report;
        rack=Live2024Rack::load(*profile,formats,s.rate,s.block,report,progress);
        if(!rack||!rack->ready()){
            report.copyToUTF8(s.error,sizeof(s.error));
            put(s.phase,-1);return 7;
        }
        for(int i=0;i<20;++i)if(rack->slotEditable(i))InterlockedOr(&s.editable,1<<i);
        s.delay=rack->delaySamples();
    }
    std::unique_ptr<Panel> window;
    int windowSlot=-1;          // which slot's plug-in window is open (0-based), or -1
    int seenCmd=0;
    // The rack as the main process sees it: every insert with its bus, bypass and whether its window can be opened.
    const auto publish=[&]{
        if(!rack)return;
        const auto list=rack->describe();
        InterlockedIncrement(&s.tableSeq);
        int k=0;
        const LONG editable=get(s.editable),faulted=get(s.faulted);
        for(const auto& x:list){
            if(k>=32)break;
            auto& e=s.table[k++];
            const bool open=x.editable&&(editable&(LONG(1)<<x.id))&&!(faulted&(LONG(1)<<x.id));
            e.id=x.id;e.bus=x.bus;
            e.flags=(x.bypass?1:0)|(x.broken?2:0)|(open?4:0)|(x.legacy?8:0);
            std::memset(e.name,0,sizeof(e.name));
            x.name.copyToUTF8(e.name,sizeof(e.name));
        }
        put(s.tableCount,k);
        InterlockedIncrement(&s.tableSeq);
    };
    unsigned seenBroken=0;
    int uiFaults=0,seenImport=0;
    std::mutex uiLock;
    // Closing a plug-in window calls into the plug-in too: do it with processing paused, and never destroy what a fault touched.
    const auto closeWindow=[&]{
        if(!window)return;
        std::lock_guard<std::mutex> lock(uiLock);
        auto* raw=window.release();
        windowSlot=-1;
        if(!live2024::guarded([&]{delete raw;}))live2024::trace("EDITOR CLOSE FAULT (ignored): "+live2024::lastFault());
    };
    // A plug-in that crashed is never touched again: its window is only hidden and then left alone, and its button is switched off.
    const auto retire=[&](int slot,const char* why){
        if(slot<0||slot>=Live2024Rack::maxSlots)return;
        InterlockedAnd(&s.editable,~(1L<<slot));
        InterlockedOr(&s.faulted,1L<<slot);
        publish();
        live2024::trace(std::string("  slot ")+std::to_string(slot+1)+" switched off: "+why);
        if(window&&windowSlot==slot){
            std::lock_guard<std::mutex> lock(uiLock);
            auto* raw=window.release();windowSlot=-1;
            live2024::guarded([&]{raw->setVisible(false);});   // never deleted
        }
    };
    std::thread dsp([&]{audio(s,work,rack.get(),uiLock);});
    publish();
    put(s.slot,-1);put(s.phase,1);
    while(!get(s.stop)&&get(s.phase)==1){
        MsgWaitForMultipleObjects(0,nullptr,FALSE,12,QS_ALLINPUT);
        MSG msg{};
        for(int i=0;i<64&&PeekMessageW(&msg,nullptr,0,0,PM_REMOVE);++i){
            if(msg.message==WM_QUIT){put(s.stop,1);break;}
            const bool clean=live2024::guarded([&]{TranslateMessage(&msg);DispatchMessageW(&msg);});
            if(!clean){
                // A plug-in window crashed while handling its own message (paint, timer, mouse). Keep the project running.
                if(++uiFaults<=20)live2024::trace("UI FAULT slot="+std::to_string(windowSlot+1)+": "+live2024::lastFault());
                retire(windowSlot,"its window crashed");
            }
        }
        if(rack){
            const unsigned now=rack->brokenSlots();
            if(now!=seenBroken){
                for(int i=0;i<Live2024Rack::maxSlots;++i)if((now&~seenBroken)&(1u<<i))retire(i,"it crashed while processing sound and is bypassed");
                seenBroken=now;
            }
        }
        if(window&&!window->isVisible())closeWindow();
        const int editor=InterlockedExchange(&s.editor,0)-1;
        if(rack&&editor>=0&&editor<Live2024Rack::maxSlots&&rack->slotEditable(editor)){
            progress(editor,6,0);closeWindow();
            Panel* made=nullptr;
            bool clean;
            {
                std::lock_guard<std::mutex> lock(uiLock);
                clean=live2024::guarded([&]{
                    auto view=rack->slotEditor(editor);
                    if(view)made=new Panel(name(editor),std::move(view));
                });
            }
            if(clean){window.reset(made);windowSlot=editor;}
            else{
                // The plug-in crashed while its window opened. Keep the project running and stop offering that window.
                live2024::trace("EDITOR FAULT slot="+std::to_string(editor+1)+": "+live2024::lastFault());
                InterlockedAnd(&s.editable,~(1L<<editor));
                publish();
            }
            put(s.slot,-1);
        }
        if(rack){
            const int ask=InterlockedExchange(&s.exportReq,0)-1;
            if(ask>=0&&ask<Live2024Rack::maxSlots){
                juce::MemoryBlock packed;bool ok;
                {std::lock_guard<std::mutex> lock(uiLock);ok=rack->exportSlot(ask,packed);}
                if(ok&&packed.getSize()<=std::size_t(stateLimit)){std::memcpy(s.stateOut,packed.getData(),packed.getSize());put(s.exportSize,LONG(packed.getSize()));}
                else put(s.exportSize,-1);
                InterlockedIncrement(&s.exportSeq);
            }
            const int arrived=int(get(s.importSeq));
            if(arrived!=seenImport){
                seenImport=arrived;
                const int slot=int(get(s.importSlot)),size=int(get(s.importSize));
                if(slot>=0&&slot<Live2024Rack::maxSlots&&size>0&&size<=stateLimit){
                    std::lock_guard<std::mutex> lock(uiLock);
                    if(rack->importSlot(slot,s.stateIn,std::size_t(size)))live2024::trace("  state of slot "+std::to_string(slot+1)+" updated from the plug-in window ("+std::to_string(size)+" bytes)");
                }
                put(s.importDone,arrived);
            }
        }
        if(rack){
            const int cmd=int(get(s.cmdSeq));
            if(cmd!=seenCmd){
                seenCmd=cmd;
                const int kind=int(get(s.cmdKind)),a=int(get(s.cmdA)),b=int(get(s.cmdB)),size=int(get(s.cmdSize));
                int result=-1;
                juce::String error;
                progress(-1,5,0);
                if(kind==1){
                    juce::PluginDescription description;
                    const auto xml=size>0&&size<int(sizeof(s.cmdData))?juce::parseXML(String::fromUTF8(s.cmdData,size)):nullptr;
                    if(xml&&description.loadFromXml(*xml)){
                        result=rack->addPlugin(description,formats,a,b,s.rate,s.block,uiLock,error);
                        if(result>=0)InterlockedOr(&s.editable,LONG(1)<<result);
                    }else error=tr("Không đọc được mô tả plugin");
                }else if(kind==2){
                    if(window&&windowSlot==a)closeWindow();
                    result=rack->removeInsert(a,uiLock)?0:-1;
                    if(result==0)InterlockedAnd(&s.editable,~(LONG(1)<<a));
                    else error=tr("Không xóa được insert");
                }else if(kind==3){
                    result=rack->setBypass(a,b!=0)?0:-1;
                }else if(kind==4){
                    result=rack->moveInsert(a,b,uiLock)?0:-1;
                }
                s.delay=rack->delaySamples();
                publish();
                std::memset(s.cmdError,0,sizeof(s.cmdError));
                error.copyToUTF8(s.cmdError,sizeof(s.cmdError));
                put(s.cmdResult,result);
                put(s.cmdDone,cmd);
                put(s.slot,-1);
            }
        }
        const int key=InterlockedExchange(&s.key,0);
        if(key&&rack){
            progress(10,7,0);
            auto result=rack->sendSongKey((key-1)%12,key>12);
            put(s.ack,result.wasOk()?key:-key);
            put(s.slot,-1);
        }
    }
    put(s.stop,1);SetEvent(work);dsp.join();window.reset();return 0;
}
}
int runProjectHost(const juce::String& token){
    if(token.length()!=32||!token.containsOnly("0123456789abcdefABCDEF"))return 1;
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX|SEM_NOOPENFILEERRORBOX);
    live2024::installProcessFaultTrace();
    const auto key=std::string("Local\\VocalProject")+token.toStdString();
    HANDLE map=OpenFileMappingA(FILE_MAP_ALL_ACCESS,FALSE,key.c_str());
    HANDLE event=OpenEventA(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,(key+"W").c_str());
    if(!map||!event)return 2;
    auto* bus=static_cast<Shared*>(MapViewOfFile(map,FILE_MAP_ALL_ACCESS,0,0,sizeof(Shared)));
    if(!bus)return 3;
    const auto code=worker(*bus,event);
    live2024::trace("plug-in process leaving, code="+std::to_string(code));
    UnmapViewOfFile(bus);CloseHandle(event);CloseHandle(map);
    return code;
}

struct ProjectHost::Impl {
    HANDLE map=nullptr,event=nullptr,job=nullptr,process=nullptr;
    Shared* bus=nullptr;
    juce::File trace;
    double last=0;
    int marker=-1,requested=0;
    int exportSeen=0;
    bool exportPending=false;
    double exportAsked=0;
    juce::File file;
    uint32_t read=0;
    int offset=0,prime=0;
    std::atomic<bool> failed{false};
    ~Impl(){
        if(bus&&process){put(bus->stop,1);SetEvent(event);WaitForSingleObject(process,150);}
        if(bus)UnmapViewOfFile(bus);
        for(auto h:{process,job,event,map})if(h)CloseHandle(h);
    }
};
namespace{std::atomic<unsigned> hostCounter{0};}
ProjectHost::ProjectHost():identity(++hostCounter),impl(std::make_unique<Impl>()){}
ProjectHost::~ProjectHost()=default;
bool ProjectHost::start(const juce::File& file,double rate,int n,int fixture){
    auto& d=*impl;
    if(d.map||n<16||n>limit)return false;
    const auto token=juce::Uuid().toString().toStdString();
    const auto key=std::string("Local\\VocalProject")+token;
    d.map=CreateFileMappingA(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Shared),key.c_str());
    if(!d.map||GetLastError()==ERROR_ALREADY_EXISTS)return false;
    d.bus=static_cast<Shared*>(MapViewOfFile(d.map,FILE_MAP_ALL_ACCESS,0,0,sizeof(Shared)));
    d.event=CreateEventA(nullptr,FALSE,FALSE,(key+"W").c_str());
    if(!d.bus||!d.event||GetLastError()==ERROR_ALREADY_EXISTS)return false;
    auto& s=*d.bus;
    d.trace=file.getSiblingFile(file.getFileNameWithoutExtension()+".trace.log");
    d.file=file;
    s.rate=rate;s.block=n;s.slot=-1;s.fixture=fixture;
    std::wstring path(file.getFullPathName().toWideCharPointer());
    if(path.size()>=4096)return false;
    std::copy(path.begin(),path.end(),s.path);
    const auto exe=juce::File::getSpecialLocation(juce::File::currentExecutableFile).getSiblingFile("VocalStudio.exe");
    std::wstring app(exe.getFullPathName().toWideCharPointer());
    auto args=L"\""+app+L"\" --project-host="+std::wstring(token.begin(),token.end());
    d.job=CreateJobObjectW(nullptr,nullptr);
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION info{};
    info.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if(!d.job||!SetInformationJobObject(d.job,JobObjectExtendedLimitInformation,&info,sizeof(info)))return false;
    STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
    if(!CreateProcessW(app.c_str(),args.data(),nullptr,nullptr,FALSE,CREATE_SUSPENDED,nullptr,nullptr,&si,&pi))return false;
    d.process=pi.hProcess;
    const bool linked=AssignProcessToJobObject(d.job,d.process)&&ResumeThread(pi.hThread)!=DWORD(-1);
    CloseHandle(pi.hThread);
    if(!linked){TerminateProcess(d.process,1);return false;}
    d.last=juce::Time::getMillisecondCounterHiRes();d.prime=n;
    return true;
}
ProjectHost::State ProjectHost::poll(){
    auto& d=*impl;
    State out;
    if(!d.process){out.title=tr("Không mở được tiến trình plugin");return out;}
    auto& s=*d.bus;
    const bool ended=WaitForSingleObject(d.process,0)!=WAIT_TIMEOUT;
    const int phase=get(s.phase),i=get(s.slot),stage=get(s.stage);
    const auto now=juce::Time::getMillisecondCounterHiRes();
    const int marker=i*32+stage;
    if(marker!=d.marker){d.marker=marker;d.last=now;}
    const int good=get(s.good),bad=get(s.bad);
    out.done=std::clamp(int(get(s.done)),0,20);
    const auto count=String(int(std::popcount(unsigned(good)&0xfffffu)))+"/20";
    const auto position=step(stage)+"  "+name(i);
    DWORD code=0;
    if(ended)GetExitCodeProcess(d.process,&code);
    if(phase==-1){
        out.title=tr("PJ chưa bật · đã nạp ")+count;
        out.detail=String::fromUTF8(s.error,int(strnlen_s(s.error,sizeof(s.error))));
    }else if(phase<0||d.failed.load()||ended){
        out.title=tr("PJ bị ngắt · đã nạp ")+count;
        if(i>=0)out.title+="\n"+position;
        out.detail=ended?tr("Tiến trình plugin dừng. Mã 0x")+String::toHexString((int)code):tr("Lỗi tín hiệu hoặc đổi cấu hình âm thanh.");
        if(i>=0)out.detail+="\n"+tr("Bước cuối  ")+position;
    }else if(phase==0){
        const int seconds=int((now-d.last)/1000);
        if(seconds>=90){out.title=tr("PJ quá thời gian chờ")+"\n"+position;}
        else{
            out.loading=true;
            out.title=tr("Đang nạp ")+String(std::clamp(i+1,0,20))+"/20  ·  "+String(seconds)+" s\n"+position;
        }
    }else{
        out.active=true;out.title=tr("HÁT LIVE · đã nạp 20/20");
        const int ack=get(s.ack);
        out.tone=!d.requested?tr("PJ · chờ tông bài"):ack==-d.requested?tr("PJ · không xác nhận được Key/Scale"):
           ack==d.requested?tr("PJ · Auto-Tune đã nhận ")+String(vocal::noteName(60+(ack-1)%12))+(ack>12?" minor":" major"):
           tr("PJ · đang gửi tông");
    }
    if(!out.loading&&!out.active)out.detail=out.title+"\n"+out.detail;
    for(int j=0;j<20;++j){
        const int bit=1<<j;
        const auto result=(good&bit)?tr("Đã nạp"):(bad&bit)?tr("Lỗi"):j==i?(out.loading?tr("Đang thử"):tr("Bị ngắt")):tr("Chưa thử");
        out.detail+="\n"+String(j+1)+". "+name(j)+"  "+result;
    }
    if(!out.loading&&!out.active){
        const auto tail=traceTail(d.trace);
        if(tail.isNotEmpty())out.detail+="\n\n"+tr("Nhật ký chi tiết")+" ("+d.trace.getFullPathName()+"):\n"+tail;
    }
    if(out.loading)out.detail=position+"\n"+out.detail;
    live=out.active;
    return out;
}
void ProjectHost::prepare(double rate,int block){
    if(!impl->bus||impl->bus->rate!=rate||impl->bus->block!=block){impl->failed=true;live=false;}
}
void ProjectHost::reset(){
    auto& d=*impl;if(!d.bus)return;
    d.read=uint32_t(get(d.bus->submitted));d.offset=0;d.prime=d.bus->block;
    put(d.bus->reset,1);SetEvent(d.event);
}
int ProjectHost::delaySamples() const noexcept{return impl->bus?impl->bus->delay+impl->bus->block:0;}
juce::StringArray ProjectHost::slotLabels() const{
    juce::StringArray list;if(ready())for(int i=0;i<20;++i)list.add(name(i));return list;
}
bool ProjectHost::slotEditable(int i) const{return ready()&&i>=0&&i<Live2024Rack::maxSlots&&(get(impl->bus->editable)&(1<<i));}
bool ProjectHost::show(int i){
    if(!slotEditable(i))return false;
    put(impl->bus->editor,i+1);
    if(impl->process)AllowSetForegroundWindow(GetProcessId(impl->process));
    return true;
}
bool ProjectHost::requestState(int i){
    if(!ready()||i<0||i>=Live2024Rack::maxSlots)return false;
    auto& d=*impl;
    if(exportBusy())return false;
    d.exportPending=true;d.exportAsked=juce::Time::getMillisecondCounterHiRes();
    d.exportSeen=int(get(d.bus->exportSeq));
    put(d.bus->exportSize,0);
    put(d.bus->exportReq,i+1);
    return true;
}
bool ProjectHost::exportBusy() const{
    auto& d=*impl;
    return d.exportPending&&juce::Time::getMillisecondCounterHiRes()-d.exportAsked<4000;
}
int ProjectHost::pollState(juce::MemoryBlock& packed){
    auto& d=*impl;
    if(!d.bus||!d.process){d.exportPending=false;return -1;}
    if(WaitForSingleObject(d.process,0)!=WAIT_TIMEOUT){d.exportPending=false;return -1;}
    if(int(get(d.bus->exportSeq))==d.exportSeen)return 0;
    d.exportPending=false;
    const int size=int(get(d.bus->exportSize));
    if(size<=0||size>stateLimit)return -1;
    packed.replaceAll(d.bus->stateOut,std::size_t(size));
    return 1;
}
bool ProjectHost::stateBusy() const{
    auto& d=*impl;
    return d.bus&&get(d.bus->importSeq)!=get(d.bus->importDone);
}
bool ProjectHost::sendState(int i,const void* data,std::size_t size){
    auto& d=*impl;
    if(!ready()||!d.bus||i<0||i>=Live2024Rack::maxSlots||!data||!size||size>std::size_t(stateLimit)||stateBusy())return false;
    std::memcpy(d.bus->stateIn,data,size);
    put(d.bus->importSlot,i);put(d.bus->importSize,LONG(size));
    InterlockedIncrement(&d.bus->importSeq);
    return true;
}
std::vector<ProjectHost::InsertRow> ProjectHost::inserts() const{
    std::vector<InsertRow> list;
    auto& d=*impl;
    if(!d.bus)return list;
    auto& s=*d.bus;
    for(int attempt=0;attempt<4;++attempt){
        const LONG before=get(s.tableSeq);
        if(before&1)continue;
        list.clear();
        const int count=std::clamp(int(get(s.tableCount)),0,32);
        for(int k=0;k<count;++k){
            const auto& e=s.table[k];
            InsertRow row;
            row.id=int(e.id);row.bus=int(e.bus);
            row.bypass=(e.flags&1)!=0;row.broken=(e.flags&2)!=0;row.editable=(e.flags&4)!=0;row.legacy=(e.flags&8)!=0;
            char text[96];
            std::memcpy(text,e.name,sizeof(text));text[95]=0;
            row.name=String::fromUTF8(text);
            list.push_back(std::move(row));
        }
        if(get(s.tableSeq)==before)break;
    }
    return list;
}
unsigned ProjectHost::insertsVersion() const noexcept{return impl->bus?unsigned(get(impl->bus->tableSeq)):0u;}
juce::File ProjectHost::projectFile() const{return impl->file;}
bool ProjectHost::commandBusy() const{
    auto& d=*impl;
    return d.bus&&get(d.bus->cmdSeq)!=get(d.bus->cmdDone);
}
bool ProjectHost::sendCommand(int kind,int a,int b,const void* data,std::size_t size){
    auto& d=*impl;
    if(!ready()||!d.bus||commandBusy()||size>=sizeof(d.bus->cmdData))return false;
    auto& s=*d.bus;
    if(size&&data)std::memcpy(s.cmdData,data,size);
    put(s.cmdKind,kind);put(s.cmdA,a);put(s.cmdB,b);put(s.cmdSize,LONG(size));
    InterlockedIncrement(&s.cmdSeq);
    SetEvent(d.event);
    return true;
}
bool ProjectHost::addInsert(int bus,int position,const juce::String& descriptionXml){
    const auto text=descriptionXml.toStdString();
    return sendCommand(1,bus,position,text.data(),text.size());
}
bool ProjectHost::removeInsert(int id){return sendCommand(2,id,0,nullptr,0);}
bool ProjectHost::bypassInsert(int id,bool on){return sendCommand(3,id,on?1:0,nullptr,0);}
bool ProjectHost::moveInsert(int id,int position){return sendCommand(4,id,position,nullptr,0);}
int ProjectHost::commandResult(juce::String& error) const{
    auto& d=*impl;
    if(!d.bus||commandBusy())return -2;
    error=String::fromUTF8(d.bus->cmdError,int(strnlen_s(d.bus->cmdError,sizeof(d.bus->cmdError))));
    return int(get(d.bus->cmdResult));
}
juce::Result ProjectHost::sendSongKey(int note,bool minor){
    if(!ready())return juce::Result::fail(tr("PJ chưa sẵn sàng"));
    impl->requested=note>=0&&note<12?note+1+(minor?12:0):0;
    put(impl->bus->ack,0);put(impl->bus->key,impl->requested);
    return juce::Result::ok();
}
void ProjectHost::render(const float* mic,bool monitoring,float gain,float balance,const juce::AudioBuffer<float>& beat,
                        float* const* outs,int channels,int n){
    auto& d=*impl;
    if(!ready()||n<=0)return;
    auto& s=*d.bus;
    auto fail=[&]{d.failed=true;live=false;micPeak=0;fxPeak=0;mixPeak=0;beatPeak=0;verbPeak=0;platePeak=0;echoPeak=0;};
    const auto seq=uint32_t(get(s.submitted));
    if(n>s.block||n>limit||seq-d.read>=capacity){fail();return;}
    auto& b=s.queue[seq%capacity];
    b.n=n;b.monitor=monitoring&&mic;b.balance=balance;b.gain=gain;
    if(b.monitor)std::copy_n(mic,n,b.mic);else std::fill_n(b.mic,n,0.f);
    for(int c=0;c<2;++c)std::copy_n(beat.getReadPointer(c),n,b.music[c]);
    InterlockedIncrement(&s.submitted);SetEvent(d.event);
    int pos=std::min(d.prime,n);d.prime-=pos;
    // Consume only published packets. Never block WASAPI on a plug-in or UI.
    while(pos<n){
        if(d.read==uint32_t(get(s.completed)))return;
        auto& pkt=s.queue[d.read%capacity];
        if(pkt.n<=d.offset||pkt.n>limit){fail();return;}
        int take=std::min(n-pos,pkt.n-d.offset);
        for(int c=0;c<std::min(channels,2);++c)if(outs[c]){
            for(int k=0;k<take;++k){
                float v=pkt.output[c][d.offset+k];
                outs[c][pos+k]=std::isfinite(v)?std::clamp(v,-.995f,.995f):0.f;
            }
        }
        micPeak=pkt.voicePeak;fxPeak=pkt.wetPeak;mixPeak=pkt.masterPeak;
        beatPeak=pkt.beatPeak;verbPeak=pkt.verbPeak;platePeak=pkt.platePeak;echoPeak=pkt.echoPeak;
        d.offset+=take;pos+=take;
        if(d.offset==pkt.n){d.offset=0;++d.read;}
    }
}
