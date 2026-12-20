#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <vst.h>
#include "Channel.h"
#include <cstring>
#include <string>
#include <algorithm>
#include <cmath>

using namespace livebridge;
static Channel* bus=nullptr;
// VST 2 uses pointer-sized value arguments in both directions on Win32.
using Callback=intptr_t (__cdecl *)(vst_effect_t*,int32_t,int32_t,intptr_t,void*,float);
static intptr_t __cdecl callback(vst_effect_t*,int32_t op,int32_t,intptr_t,void* p,float){
    switch(op){
        case VST_HOST_OPCODE_VST_VERSION:return 2400;
        case VST_HOST_OPCODE_CURRENT_EFFECT_ID:return bus->id;
        case VST_HOST_OPCODE_GET_SAMPLE_RATE:return bus->rate;
        case VST_HOST_OPCODE_GET_BLOCK_SIZE:return bus->block;
        case VST_HOST_OPCODE_VENDOR_NAME:
        case VST_HOST_OPCODE_PRODUCT_NAME:if(p){std::memcpy(p,"VocalStudio",12);return 1;}return 0;
        case VST_HOST_OPCODE_VENDOR_VERSION:case VST_HOST_OPCODE_LANGUAGE:return 1;
        default:return 0;
    }
}
static LRESULT CALLBACK panelProc(HWND w,UINT m,WPARAM wp,LPARAM lp){
    if(m==WM_CLOSE){ShowWindow(w,SW_HIDE);return 0;}
    return DefWindowProcW(w,m,wp,lp);
}
int WINAPI wWinMain(HINSTANCE module,HINSTANCE,PWSTR cmd,int){
    std::wstring key(cmd);
    if(key.size()!=32||key.find_first_not_of(L"0123456789abcdefABCDEF")!=std::wstring::npos)return 1;
    key=L"Local\\VocalRoom"+key;
    HANDLE map=OpenFileMappingW(FILE_MAP_ALL_ACCESS,FALSE,key.c_str());
    if(!map)return 2;
    bus=static_cast<Channel*>(MapViewOfFile(map,FILE_MAP_ALL_ACCESS,0,0,sizeof(Channel)));
    HANDLE work=OpenEventW(SYNCHRONIZE,FALSE,(key+L"W").c_str());
    HANDLE ready=OpenEventW(EVENT_MODIFY_STATE,FALSE,(key+L"R").c_str());
    if(!bus||!work||!ready||bus->block<1||bus->block>limit||bus->rate<8000||bus->rate>384000||
       !bus->length||bus->length>sizeof(bus->bank)||bus->file[1023])return 3;
    std::wstring file(bus->file);
    auto name=file.substr(file.find_last_of(L"\\/")+1);
    if(!((_wcsicmp(name.c_str(),L"ArtsAcousticReverb.dll")==0&&bus->id==0x41415262u)
       ||(_wcsicmp(name.c_str(),L"RoomTest32.dll")==0&&bus->id==0x54657374u)))return 4;
    auto dll=LoadLibraryExW(file.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!dll)return 5;
    using Entry=vst_effect_t* (__cdecl *)(Callback);
    auto entry=reinterpret_cast<Entry>(GetProcAddress(dll,"VSTPluginMain"));
    if(!entry)entry=reinterpret_cast<Entry>(GetProcAddress(dll,"main"));
    if(!entry)entry=reinterpret_cast<Entry>(GetProcAddress(dll,"_VSTPluginMain"));
    if(!entry)return 6;
    auto* e=entry(callback);
    if(!e||e->magic_number!=VST_MAGICNUMBER||!e->control||!e->process_float||uint32_t(e->unique_id)!=bus->id)return 7;
    auto call=[&](int op,intptr_t val=0,void* ptr=nullptr,float f=0.f){return e->control(e,op,0,val,ptr,f);};
    call(VST_EFFECT_OPCODE_CREATE);
    call(VST_EFFECT_OPCODE_SET_SAMPLE_RATE,0,nullptr,float(bus->rate));
    call(VST_EFFECT_OPCODE_SET_BLOCK_SIZE,bus->block);
    if(e->num_inputs!=2||e->num_outputs!=2||!(e->flags&VST_EFFECT_FLAG_CHUNKS))return 8;
    const auto accepted=call(VST_EFFECT_OPCODE_SET_CHUNK_DATA,bus->length,bus->bank);
    void* readback=nullptr;
    auto length=call(VST_EFFECT_OPCODE_GET_CHUNK_DATA,0,&readback);
    if(accepted<0||!readback||length<=0||length>1024*1024||
       (!accepted&&(uint32_t(length)!=bus->length||std::memcmp(readback,bus->bank,length))))return 9;
    const auto start=[&]{call(VST_EFFECT_OPCODE_SUSPEND_RESUME,1);call(VST_EFFECT_OPCODE_PROCESS_BEGIN);};
    const auto stop=[&]{call(VST_EFFECT_OPCODE_PROCESS_END);call(VST_EFFECT_OPCODE_SUSPEND_RESUME);};
    start();
    bus->delay=e->delay;
    bus->editor=(e->flags&VST_EFFECT_FLAG_EDITOR)!=0;
    WNDCLASSW cls{};cls.lpfnWndProc=panelProc;cls.hInstance=module;cls.lpszClassName=L"VocalRoom32";
    RegisterClassW(&cls);
    HWND panel=nullptr;
    SetThreadPriority(GetCurrentThread(),THREAD_PRIORITY_ABOVE_NORMAL);
    InterlockedExchange(&bus->ready,1);SetEvent(ready);
    auto tick=GetTickCount64();
    while(!bus->stop){
        MsgWaitForMultipleObjects(1,&work,FALSE,25,QS_ALLINPUT);
        if(InterlockedExchange(&bus->reset,0)){stop();start();}
        while(!bus->stop && bus->completed!=bus->submitted){
            auto& b=bus->packets[uint32_t(bus->completed)%capacity];
            if(b.size<=0||b.size>int(bus->block))return 10;
            const float* in[]={b.input[0],b.input[1]};
            float* out[]={b.output[0],b.output[1]};
            e->process_float(e,in,out,b.size);
            InterlockedIncrement(&bus->completed);
        }
        if(InterlockedExchange(&bus->show,0)&&bus->editor){
            if(!panel){
                panel=CreateWindowExW(0,cls.lpszClassName,L"Vocal Studio - ArtsAcousticReverb",WS_OVERLAPPEDWINDOW,
                    CW_USEDEFAULT,CW_USEDEFAULT,880,600,nullptr,nullptr,module,nullptr);
                if(panel){
                    call(VST_EFFECT_OPCODE_EDITOR_OPEN,0,panel);
                    vst_rect_t* r=nullptr;call(VST_EFFECT_OPCODE_EDITOR_GET_RECT,0,&r);
                    if(r){RECT rect{0,0,r->right-r->left,r->bottom-r->top};
                        AdjustWindowRect(&rect,WS_OVERLAPPEDWINDOW,FALSE);
                        SetWindowPos(panel,nullptr,0,0,rect.right-rect.left,rect.bottom-rect.top,SWP_NOMOVE|SWP_NOZORDER);}
                }
            }
            if(panel){
                // A background process may not take the foreground, so the window is made topmost: it can never sink behind the main window or the browser.
                ShowWindow(panel,SW_SHOWNORMAL);
                SetWindowPos(panel,HWND_TOPMOST,0,0,0,0,SWP_NOMOVE|SWP_NOSIZE|SWP_SHOWWINDOW);
                BringWindowToTop(panel);SetForegroundWindow(panel);
            }
        }
        MSG m{};
        for(int i=0;i<32&&PeekMessageW(&m,nullptr,0,0,PM_REMOVE);++i){TranslateMessage(&m);DispatchMessageW(&m);}
        if(panel&&IsWindowVisible(panel)&&GetTickCount64()-tick>=33){call(0x13);tick=GetTickCount64();}
    }
    if(panel){call(VST_EFFECT_OPCODE_EDITOR_CLOSE);DestroyWindow(panel);}
    stop();call(VST_EFFECT_OPCODE_DESTROY);FreeLibrary(dll);
    return 0;
}
