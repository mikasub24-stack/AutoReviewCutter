#include "RackController.h"
#include <algorithm>
#include <cstring>

namespace {
juce::String u(const char* s){return juce::String::fromUTF8(s);}
double now(){return juce::Time::getMillisecondCounterHiRes();}
}
juce::String RackController::busName(int bus){
    static const char* names[busTotal]={"MIC","NHẠC","VERB","PLATE","ECHO","MASTER"};
    return bus>=0&&bus<busTotal?u(names[bus]):juce::String();
}
RackController::RackController(StudioEngine& e):engine(e){
    engine.slotEdited=[this](int slot){
        if(slot>=0){stateful.insert(slot);touch();}
    };
    text=catalog.status();
    startTimer(50);
}
RackController::~RackController(){
    stopTimer();
    engine.slotEdited=nullptr;
}
std::vector<ProjectHost::InsertRow> RackController::rows() const{
    if(auto* h=engine.project())return h->inserts();
    return {};
}
juce::File RackController::fileFor(ProjectHost& h) const{
    auto name=h.projectFile().getFileNameWithoutExtension();
    if(name.isEmpty())name="project";
    return PluginCatalog::folder().getChildFile(name+".rack.xml");
}
bool RackController::hasSaved() const{
    if(auto* h=engine.project())return fileFor(*h).existsAsFile();
    return false;
}
void RackController::touch(){
    if(applying)return;
    dirty=true;dirtyAt=now();
}
void RackController::add(int bus,const juce::PluginDescription& description){
    const auto xml=description.createXml();
    if(!xml){say(u("Không đọc được mô tả plugin."));return;}
    Op op;op.kind=1;op.a=bus;op.b=-1;op.xml=xml->toString();
    queue.push_back(op);
    say(u("Đang thêm ")+description.name+u(" vào ")+busName(bus)+u("… (có thể mất vài giây)"));
}
void RackController::remove(int id){
    engine.closeProjectSlot(id);
    Op op;op.kind=2;op.a=id;queue.push_back(op);
}
void RackController::bypass(int id,bool on){Op op;op.kind=3;op.a=id;op.b=on?1:0;queue.push_back(op);}
void RackController::bypassBus(int bus,bool on){
    for(const auto& row:rows())if(row.bus==bus&&row.bypass!=on)bypass(row.id,on);
}
void RackController::move(int id,int position){Op op;op.kind=4;op.a=id;op.b=position;queue.push_back(op);}
void RackController::open(int id){
    if(!engine.showProjectSlot(id))say(u("Insert này không mở được bảng chỉnh (plugin đã bị tắt sau khi sập, hoặc chưa sẵn sàng)."));
}
void RackController::save(){
    if(applying||saving||!engine.project())return;
    exportIds.clear();blobs.clear();
    const auto list=rows();
    for(const auto& row:list)
        if(row.editable&&!row.legacy&&(row.id>=20||stateful.count(row.id)))exportIds.push_back(row.id);
    saving=true;exporting=-1;dirty=false;
    say(u("Đang lưu rack…"));
}
void RackController::forget(){
    if(auto* h=engine.project()){
        fileFor(*h).deleteFile();
        say(u("Đã xóa rack đã lưu. Lần nạp PJ sau sẽ về đúng như file gốc."));
    }
}
void RackController::beginProject(ProjectHost& h){
    plan.clear();idOf.clear();queue.clear();states.clear();inFlight=false;applying=false;applyPhase=0;
    stateful.clear();blobs.clear();exportIds.clear();saving=false;dirty=false;exporting=-1;
    const auto file=fileFor(h);
    const auto xml=file.existsAsFile()?juce::parseXML(file):nullptr;
    if(!xml||!xml->hasTagName("RACK"))return;
    for(auto* e:xml->getChildWithTagNameIterator("INSERT")){
        Saved s;
        s.key=e->getStringAttribute("key");s.id=e->getIntAttribute("id",-1);
        s.bus=e->getIntAttribute("bus");s.pos=e->getIntAttribute("pos");
        s.added=e->getIntAttribute("added")!=0;s.removed=e->getIntAttribute("removed")!=0;s.bypass=e->getIntAttribute("bypass")!=0;
        const auto blob=e->getStringAttribute("blob");
        if(blob.isNotEmpty()){
            juce::MemoryOutputStream out;
            if(juce::Base64::convertFromBase64(out,blob))s.blob=out.getMemoryBlock();
        }
        if(s.key.isEmpty())continue;
        if(s.added&&s.blob.getSize()<8)continue;       // an added plug-in cannot be rebuilt without its description
        if(!s.added&&s.blob.getSize()>0)stateful.insert(s.id);
        plan.push_back(std::move(s));
    }
    if(!plan.empty()){applying=true;applyPhase=0;applyStarted=now();say(u("Đang áp rack đã lưu của bạn lên PJ…"));}
}
void RackController::finish(ProjectHost& h){
    juce::String error;
    const int result=h.commandResult(error);
    inFlight=false;
    switch(current.kind){
        case 1:
            if(result>=0){
                if(current.key.isNotEmpty())idOf[current.key]=result;
                stateful.insert(result);
                if(!applying){touch();say(u("Đã thêm plugin. Nhấp đúp vào dòng để mở bảng chỉnh."));open(result);}
            }else say(u("Không thêm được plugin: ")+(error.isNotEmpty()?error:u("PJ không nhận.")));
            break;
        case 2:
            if(result>=0){touch();if(!applying)say(u("Đã xóa insert."));}
            else say(u("Không xóa được insert."));
            break;
        case 3:case 4:
            if(result>=0)touch();
            break;
        default:break;
    }
    if(changed)changed();
}
void RackController::applyStep(ProjectHost& h){
    const auto list=h.inserts();
    if(applyPhase==0){
        if(list.size()<20){
            if(now()-applyStarted>20000){applying=false;say(u("PJ chưa sẵn sàng để áp rack đã lưu."));}
            return;
        }
        for(const auto& s:plan)if(s.removed&&!s.added&&s.id>=0&&s.id<20){Op op;op.kind=2;op.a=s.id;queue.push_back(op);}
        std::vector<const Saved*> added;
        for(const auto& s:plan)if(s.added&&!s.removed)added.push_back(&s);
        for(const auto* s:added){
            const auto* bytes=static_cast<const std::uint8_t*>(s->blob.getData());
            std::uint32_t length=0;
            if(s->blob.getSize()<4)continue;
            std::memcpy(&length,bytes,4);
            if(std::size_t(length)+4>=s->blob.getSize())continue;
            Op op;op.kind=1;op.a=s->bus;op.b=-1;op.key=s->key;
            op.xml=juce::String::fromUTF8(reinterpret_cast<const char*>(bytes+4),int(length));
            queue.push_back(op);
        }
        applyPhase=1;
        return;
    }
    const auto idFor=[&](const Saved& s){
        if(!s.added)return s.id;
        const auto it=idOf.find(s.key);
        return it==idOf.end()?-1:it->second;
    };
    if(applyPhase==1){
        // Plug-in settings, then the on/off switches.
        for(const auto& s:plan){
            const int id=idFor(s);
            if(s.removed||id<0||s.blob.getSize()<8)continue;
            const auto* bytes=static_cast<const std::uint8_t*>(s.blob.getData());
            std::uint32_t length=0;
            std::memcpy(&length,bytes,4);
            if(std::size_t(length)+4>=s.blob.getSize())continue;
            states.emplace_back(id,juce::MemoryBlock(bytes+4+length,s.blob.getSize()-4-length));
        }
        for(const auto& s:plan){
            const int id=idFor(s);
            if(!s.removed&&id>=0&&s.bypass){Op op;op.kind=3;op.a=id;op.b=1;queue.push_back(op);}
        }
        applyPhase=2;applyStarted=now();
        return;
    }
    if(h.stateBusy()){
        if(now()-applyStarted>20000){applying=false;states.clear();say(u("PJ không nhận kịp cấu hình đã lưu."));}
        return;
    }
    if(!states.empty()){
        const auto& next=states.front();
        h.sendState(next.first,next.second.getData(),next.second.getSize());
        states.pop_front();applyStarted=now();
        return;
    }
    // Order, one move at a time, looking at the rack again after each.
    for(int bus=0;bus<busTotal;++bus){
        std::vector<const Saved*> wanted;
        for(const auto& s:plan)if(!s.removed&&s.bus==bus&&idFor(s)>=0)wanted.push_back(&s);
        std::sort(wanted.begin(),wanted.end(),[](const Saved* a,const Saved* b){return a->pos<b->pos;});
        std::vector<int> have;
        for(const auto& r:list)if(r.bus==bus)have.push_back(r.id);
        std::vector<int> want;
        for(const auto* s:wanted){
            const int id=idFor(*s);
            if(std::find(have.begin(),have.end(),id)!=have.end())want.push_back(id);
        }
        for(std::size_t p=0;p<want.size();++p){
            if(p<have.size()&&have[p]==want[p])continue;
            Op op;op.kind=4;op.a=want[p];op.b=int(p);queue.push_back(op);
            return;
        }
    }
    applying=false;
    engine.toneResend=true;   // the saved settings may hold an older key
    say(u("Đã áp rack đã lưu: ")+juce::String(int(list.size()))+u(" insert."));
}
void RackController::saveStep(ProjectHost& h){
    if(exporting>=0){
        juce::MemoryBlock packed;
        const int got=h.pollState(packed);
        if(got==1){blobs[exporting]=packed;exporting=-1;}
        else if(got<0||now()-exportStarted>5000)exporting=-1;
        return;
    }
    while(!exportIds.empty()){
        const int id=exportIds.front();
        if(h.exportBusy())return;
        if(!h.requestState(id)){exportIds.pop_front();continue;}
        exportIds.pop_front();exporting=id;exportStarted=now();
        return;
    }
    writeFile(h);
    saving=false;
}
void RackController::writeFile(ProjectHost& h){
    const auto list=h.inserts();
    juce::XmlElement root("RACK");
    root.setAttribute("project",h.projectFile().getFileName());
    std::map<int,int> position;
    std::set<int> present;
    for(const auto& r:list){
        present.insert(r.id);
        const bool added=r.id>=20;
        const auto found=blobs.find(r.id);
        if(added&&found==blobs.end())continue;          // never got its settings: leave it out rather than save something broken
        auto* e=root.createNewChildElement("INSERT");
        e->setAttribute("key",(added?"a":"p")+juce::String(r.id));
        e->setAttribute("id",r.id);e->setAttribute("bus",r.bus);e->setAttribute("pos",position[r.bus]++);
        e->setAttribute("bypass",r.bypass?1:0);
        if(added)e->setAttribute("added",1);
        if(found!=blobs.end())e->setAttribute("blob",juce::Base64::toBase64(found->second.getData(),found->second.getSize()));
    }
    for(int id=0;id<20;++id)if(!present.count(id)){
        auto* e=root.createNewChildElement("INSERT");
        e->setAttribute("key","p"+juce::String(id));e->setAttribute("id",id);e->setAttribute("removed",1);
    }
    const auto file=fileFor(h);
    file.getParentDirectory().createDirectory();
    if(root.writeTo(file))say(u("Đã lưu rack của bạn. Lần sau nạp PJ sẽ tự áp lại."));
    else say(u("Không ghi được file rack."));
}
void RackController::timerCallback(){
    auto* h=engine.project();
    if(!h){
        if(lastHost!=0){lastHost=0;queue.clear();inFlight=false;applying=false;saving=false;if(changed)changed();}
        return;
    }
    if(h->id()!=lastHost){lastHost=h->id();beginProject(*h);}
    if(inFlight){
        if(h->commandBusy())return;
        finish(*h);
    }
    if(!queue.empty()){
        if(h->commandBusy())return;
        current=queue.front();
        bool sent=false;
        switch(current.kind){
            case 1:sent=h->addInsert(current.a,current.b,current.xml);break;
            case 2:sent=h->removeInsert(current.a);break;
            case 3:sent=h->bypassInsert(current.a,current.b!=0);break;
            case 4:sent=h->moveInsert(current.a,current.b);break;
            default:break;
        }
        queue.pop_front();
        inFlight=sent;
        return;
    }
    if(applying){applyStep(*h);return;}
    if(saving){saveStep(*h);return;}
    if(dirty&&now()-dirtyAt>2500)save();
}
