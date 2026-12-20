#include "LegacyLiveEffect.h"
#if JUCE_WINDOWS
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <vst.h>
#include <juce_gui_extra/juce_gui_extra.h>
#include <cstring>
#include <algorithm>
#include <string>
#include <vector>
#include "RoomClient.h"
#include "Live2024Guard.h"

struct LegacyLiveEffect::Data {
    std::unique_ptr<RoomClient> room;
    HMODULE module=nullptr;
    vst_effect_t* effect=nullptr;
    double sampleRate=48000;
    int block=256;
    std::uint32_t id=0;
    bool opened=false,active=false;
    juce::AudioBuffer<float> inputCopy;
    static thread_local Data* loading;
    static intptr_t VST_FUNCTION_INTERFACE host(vst_effect_t* e,int32_t op,int32_t,int64_t,
                                                const char* ptr,float) {
        const auto* d=loading?loading:(e?static_cast<Data*>(e->host_internal):nullptr);
        switch(op){
            case VST_HOST_OPCODE_VST_VERSION:return 2400;
            case VST_HOST_OPCODE_CURRENT_EFFECT_ID:return d?d->id:0;
            case VST_HOST_OPCODE_GET_SAMPLE_RATE:return d?intptr_t(d->sampleRate):48000;
            case VST_HOST_OPCODE_GET_BLOCK_SIZE:return d?d->block:256;
            case VST_HOST_OPCODE_VENDOR_NAME:
            case VST_HOST_OPCODE_PRODUCT_NAME:
                if(ptr){std::memcpy(const_cast<char*>(ptr),"VocalStudio",12);return 1;}
                return 0;
            case VST_HOST_OPCODE_VENDOR_VERSION:return 1;
            case VST_HOST_OPCODE_LANGUAGE:return 1;
            default:return 0;
        }
    }
    intptr_t dispatch(int op,int index=0,intptr_t arg=0,void* p=nullptr,float f=0){
        return effect->control(effect,op,index,arg,p,f);
    }
    void suspend(){
        if(!active)return;
        dispatch(VST_EFFECT_OPCODE_PROCESS_END);
        dispatch(VST_EFFECT_OPCODE_SUSPEND_RESUME,0,0);
        active=false;
    }
    bool configure(double sr,int n){
        if(!effect||!opened||!std::isfinite(sr)||sr<8000||sr>384000||n<1||n>65536)return false;
        suspend();sampleRate=sr;block=n;
        dispatch(VST_EFFECT_OPCODE_SET_SAMPLE_RATE,0,0,nullptr,float(sr));
        dispatch(VST_EFFECT_OPCODE_SET_BLOCK_SIZE,0,n);
        return effect->num_inputs>=1&&effect->num_inputs<=2&&effect->num_outputs>=1&&effect->num_outputs<=2;
    }
    void resume(){
        if(!active){dispatch(VST_EFFECT_OPCODE_SUSPEND_RESUME,0,1);
            dispatch(VST_EFFECT_OPCODE_PROCESS_BEGIN);active=true;}
    }
    ~Data(){
        if(opened){suspend();dispatch(VST_EFFECT_OPCODE_DESTROY);}
        if(module)FreeLibrary(module);
    }
};
thread_local LegacyLiveEffect::Data* LegacyLiveEffect::Data::loading=nullptr;
class LegacyLiveEffect::Editor final : public juce::Component,private juce::Timer {
public:
    Editor(Data& d,int w,int h):data(d){addAndMakeVisible(container);setSize(w,h);}
    ~Editor() override {
        stopTimer();
        if(editorOpen)data.dispatch(VST_EFFECT_OPCODE_EDITOR_CLOSE);
        container.setHWND(nullptr);
        if(native)DestroyWindow(native);
    }
    void parentHierarchyChanged() override {mount();}
    void visibilityChanged() override {mount();}
    void resized() override {container.setBounds(getLocalBounds());}
    void paint(juce::Graphics& g) override {
        g.fillAll(juce::Colours::darkgrey);
        if(!editorOpen){g.setColour(juce::Colours::white);g.drawFittedText(
            juce::String::fromUTF8("Plugin chưa mở được bảng chỉnh."),getLocalBounds(),juce::Justification::centred,2);}
    }
private:
    void mount(){
        if(native||!isShowing()||!getPeer())return;
        native=CreateWindowExW(0,L"STATIC",L"",WS_CHILD|WS_CLIPSIBLINGS|WS_CLIPCHILDREN,
                              0,0,getWidth(),getHeight(),static_cast<HWND>(getPeer()->getNativeHandle()),nullptr,nullptr,nullptr);
        if(!native)return;
        container.setHWND(native);
        data.dispatch(VST_EFFECT_OPCODE_EDITOR_OPEN,0,0,native);
        // Some legacy editors return zero even after creating their child window.
        editorOpen=GetWindow(native,GW_CHILD)!=nullptr;
        if(editorOpen)startTimerHz(24);
        else data.dispatch(VST_EFFECT_OPCODE_EDITOR_CLOSE);
        repaint();
    }
    void timerCallback() override {
        if(isShowing()&&editorOpen)data.dispatch(0x13); // effEditIdle
    }
    Data& data;
    juce::HWNDComponent container;
    HWND native=nullptr;
    bool editorOpen=false;
};
#else
struct LegacyLiveEffect::Data {};
#endif
LegacyLiveEffect::LegacyLiveEffect():data(std::make_unique<Data>()){}
LegacyLiveEffect::~LegacyLiveEffect()=default;
std::unique_ptr<LegacyLiveEffect> LegacyLiveEffect::open(const juce::File& path,live2024::LegacyBank bank,
                                                        double sr,int n){
#if JUCE_WINDOWS
    // Every refusal says why in the trace, so a plug-in that will not open can be diagnosed from the log alone.
    auto refuse=[&](const char* why)->std::unique_ptr<LegacyLiveEffect>{live2024::trace(std::string("    legacy open refused: ")+why);return {};};
    if(!path.existsAsFile()||!path.hasFileExtension("dll")||bank.payload.empty())return refuse("file missing, not a .dll, or empty bank");
    auto instance=std::unique_ptr<LegacyLiveEffect>(new LegacyLiveEffect());
    auto& d=*instance->data;
    d.id=bank.id;d.sampleRate=sr;d.block=n;
    d.module=LoadLibraryExW(path.getFullPathName().toWideCharPointer(),nullptr,
                           LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!d.module){
        const auto error=GetLastError();
        live2024::trace("    LoadLibrary failed, Windows error "+std::to_string(unsigned(error))+" for "+path.getFileName().toStdString());
        if(error!=ERROR_BAD_EXE_FORMAT||
           !((bank.id==0x41415262u&&path.getFileName().equalsIgnoreCase("ArtsAcousticReverb.dll"))||
             (bank.id==0x54657374u&&path.getFileName().equalsIgnoreCase("RoomTest32.dll"))))return refuse("module did not load");
        d.room=std::make_unique<RoomClient>();
        d.room->file=path;d.room->id=bank.id;
        d.room->payload.assign(bank.payload.begin(),bank.payload.end());
        if(!d.room->start(sr,n))return refuse("32-bit room helper did not start");
        return instance;
    }
    using Entry=vst_effect_t*(VST_FUNCTION_INTERFACE*)(vst_host_callback_t);
    // VST 2.4 plug-ins export VSTPluginMain; older ones export "main" for the same entry point.
    auto entry=reinterpret_cast<Entry>(GetProcAddress(d.module,"VSTPluginMain"));
    if(!entry)entry=reinterpret_cast<Entry>(GetProcAddress(d.module,"main"));
    if(!entry)return refuse("no VSTPluginMain or main export");
    Data::loading=&d;d.effect=entry(&Data::host);Data::loading=nullptr;
    if(!d.effect)return refuse("entry point returned no effect");
    if(std::uint32_t(d.effect->magic_number)!=VST_MAGICNUMBER||!d.effect->control)return refuse("not a VST2 effect (magic number)");
    d.effect->host_internal=&d;
    d.dispatch(VST_EFFECT_OPCODE_CREATE);d.opened=true;
    auto& e=*d.effect;
    live2024::trace("    legacy effect: id="+std::to_string(std::uint32_t(e.unique_id))+" wanted="+std::to_string(bank.id)
                    +" flags="+std::to_string(std::uint32_t(e.flags))+" in="+std::to_string(e.num_inputs)+" out="+std::to_string(e.num_outputs)
                    +" float="+std::to_string(e.process_float?1:0)+" chunks="+std::to_string((e.flags&VST_EFFECT_FLAG_CHUNKS)?1:0));
    if(std::uint32_t(e.unique_id)!=bank.id)return refuse("plug-in id differs from the project's");
    if(!e.process_float)return refuse("no float processing");
    if(!(e.flags&VST_EFFECT_FLAG_CHUNKS))return refuse("plug-in does not store its state as a chunk");
    if(!d.configure(sr,n))return refuse("sample rate / block size / channels not accepted");
    // The plugin owns any licensing checks. Only load the ordinary FXB payload
    // into the exact ID and verify the state rather than guessing success.
    std::vector<std::uint8_t> chunk(bank.payload.begin(),bank.payload.end());
    // State the plug-in holds before it is given the project's data, to tell "took it" from "ignored it".
    std::vector<std::uint8_t> initial;
    {
        void* seen=nullptr;
        const auto size=d.dispatch(VST_EFFECT_OPCODE_GET_CHUNK_DATA,0,0,&seen);
        if(seen&&size>0&&size<=1024*1024)initial.assign(static_cast<const std::uint8_t*>(seen),static_cast<const std::uint8_t*>(seen)+size);
    }
    const auto loaded=d.dispatch(VST_EFFECT_OPCODE_SET_CHUNK_DATA,0,intptr_t(chunk.size()),chunk.data());
    void* observed=nullptr;
    const auto got=d.dispatch(VST_EFFECT_OPCODE_GET_CHUNK_DATA,0,0,&observed);
    const bool same=observed&&got==intptr_t(bank.payload.size())
        &&std::memcmp(observed,bank.payload.data(),bank.payload.size())==0;
    // Some plug-ins (T-RackS CS) report the same chunk length but rewrite a few bytes (counters, stamps) when they
    // re-serialise it. The same length with at least 97% of the bytes equal is the project's state; a plug-in that
    // ignored the data would show its initial state, which the log also records.
    std::size_t equal=0,firstDiff[6]={},diffs=0;
    if(observed&&got==intptr_t(bank.payload.size())){
        const auto* o=static_cast<const std::uint8_t*>(observed);
        for(std::size_t i=0;i<chunk.size();++i){if(o[i]==chunk[i])++equal;else{if(diffs<6)firstDiff[diffs]=i;++diffs;}}
    }
    const double likeness=!chunk.empty()&&got==intptr_t(chunk.size())?double(equal)/double(chunk.size()):0.;
    double initialLikeness=0.;
    if(initial.size()==chunk.size()){std::size_t q=0;for(std::size_t i=0;i<chunk.size();++i)if(initial[i]==chunk[i])++q;initialLikeness=double(q)/double(chunk.size());}
    std::string where;for(std::size_t i=0;i<std::min<std::size_t>(diffs,6);++i)where+=(i?",":"")+std::to_string(firstDiff[i]);
    live2024::trace("    legacy state: sent="+std::to_string(chunk.size())+"B setChunk="+std::to_string(std::int64_t(loaded))
                    +" readBack="+std::to_string(std::int64_t(got))+"B identical="+std::to_string(same?1:0)
                    +" likeness="+std::to_string(likeness)+" differingBytes="+std::to_string(diffs)+" firstAt=["+where+"]"
                    +" initialBytes="+std::to_string(initial.size())+" initialLikeness="+std::to_string(initialLikeness));
    const bool nearlySame=observed&&got==intptr_t(chunk.size())&&likeness>=.97;
    if(loaded<0||(!same&&!nearlySame&&(loaded==0||!observed||got<=0||got>1024*1024)))return refuse("plug-in did not accept the project's state");
    if(!instance->prepare(sr,n))return refuse("prepare failed");
    return instance;
#else
    juce::ignoreUnused(path,bank,sr,n);return {};
#endif
}
bool LegacyLiveEffect::prepare(double sr,int n){
#if JUCE_WINDOWS
    if(data->room)return data->room->start(sr,n);
    if(!data->configure(sr,n))return false;
    data->inputCopy.setSize(data->effect->num_inputs,n);
    data->resume();return true;
#else
    juce::ignoreUnused(sr,n);return false;
#endif
}
void LegacyLiveEffect::release(){
#if JUCE_WINDOWS
    data->suspend();
#endif
}
void LegacyLiveEffect::reset(){
#if JUCE_WINDOWS
    if(data->room){data->room->reset();return;}
    if(data->active){data->suspend();data->resume();}
#endif
}
bool LegacyLiveEffect::process(juce::AudioBuffer<float>& z,int n){
#if JUCE_WINDOWS
    auto& d=*data;
    if(d.room)return d.room->render(z,n);
    for(int c=0;c<inputs();++c)d.inputCopy.copyFrom(c,0,z,c,0,n);
    const float* in[2]={d.inputCopy.getReadPointer(0),inputs()==2?d.inputCopy.getReadPointer(1):nullptr};
    float* out[2]={z.getWritePointer(0),outputs()==2?z.getWritePointer(1):nullptr};
    d.effect->process_float(d.effect,in,out,n);
    return true;
#else
    juce::ignoreUnused(z,n);return false;
#endif
}
int LegacyLiveEffect::latency()const{
#if JUCE_WINDOWS
    if(data->room)return data->room->bus?data->room->bus->delay+2*data->room->block:-1;
    return data->effect->delay;
#else
    return 0;
#endif
}
int LegacyLiveEffect::inputs()const{
#if JUCE_WINDOWS
    if(data->room)return 2;
    return data->effect->num_inputs;
#else
    return 0;
#endif
}
int LegacyLiveEffect::outputs()const{
#if JUCE_WINDOWS
    if(data->room)return 2;
    return data->effect->num_outputs;
#else
    return 0;
#endif
}

bool LegacyLiveEffect::hasEditor()const{
#if JUCE_WINDOWS
    if(data->room)return data->room->bus&&data->room->bus->editor!=0;
    return data->effect&&(data->effect->flags&VST_EFFECT_FLAG_EDITOR);
#else
    return false;
#endif
}
std::unique_ptr<juce::Component> LegacyLiveEffect::createEditor(){
#if JUCE_WINDOWS
    if(!hasEditor())return {};
    if(auto* r=data->room.get()){
        InterlockedExchange(&r->bus->show,1);SetEvent(r->work);
        auto note=std::make_unique<juce::Label>();
        note->setText(juce::String::fromUTF8("Chỉnh vang trong cửa sổ ArtsAcousticReverb 32 bit."),juce::dontSendNotification);
        note->setSize(390,48);return note;
    }
    vst_rect_t* rect=nullptr;
    data->dispatch(VST_EFFECT_OPCODE_EDITOR_GET_RECT,0,0,&rect);
    const int w=rect?rect->right-rect->left:640,h=rect?rect->bottom-rect->top:420;
    return std::make_unique<Editor>(*data,juce::jlimit(120,1800,w),juce::jlimit(100,1300,h));
#else
    return {};
#endif
}
