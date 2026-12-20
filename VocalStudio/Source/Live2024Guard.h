#pragma once
// Crash isolation and step-by-step trace for the third-party plug-in loader.
// No JUCE dependency, so the unit tests can include it directly.
#include <cstdio>
#include <cstring>
#include <exception>
#include <filesystem>
#include <string>
#include <type_traits>
#if defined(_WIN32)
 #ifndef NOMINMAX
  #define NOMINMAX
 #endif
 #ifndef WIN32_LEAN_AND_MEAN
  #define WIN32_LEAN_AND_MEAN
 #endif
 #include <windows.h>
#endif

namespace live2024 {
inline std::filesystem::path& traceFilePath(){static std::filesystem::path p;return p;}
inline char* faultBuffer(){static char text[640]="";return text;}
inline std::string lastFault(){return faultBuffer();}

// Appends one UTF-8 line and hands it to the OS at once, so the line survives the process being killed.
inline void trace(const std::string& line){
    const auto& path=traceFilePath();
    if(path.empty())return;
#if defined(_WIN32)
    HANDLE file=CreateFileW(path.c_str(),FILE_APPEND_DATA,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(file==INVALID_HANDLE_VALUE)return;
    SYSTEMTIME t{};GetLocalTime(&t);
    char stamp[48];
    std::snprintf(stamp,sizeof(stamp),"%02d:%02d:%02d.%03d  ",int(t.wHour),int(t.wMinute),int(t.wSecond),int(t.wMilliseconds));
    const std::string text=std::string(stamp)+line+"\r\n";
    DWORD written=0;
    WriteFile(file,text.data(),DWORD(text.size()),&written,nullptr);
    CloseHandle(file);
#else
    if(auto* f=std::fopen(path.string().c_str(),"ab")){
        std::fwrite(line.data(),1,line.size(),f);std::fputc('\n',f);std::fclose(f);
    }
#endif
}
// An empty path turns the trace off. With reset the previous run's lines are removed.
inline void setTraceFile(const std::filesystem::path& path,bool reset){
    traceFilePath()=path;
    if(reset&&!path.empty()){std::error_code ignored;std::filesystem::remove(path,ignored);}
}

#if defined(_WIN32)
// Describes an exception as "0xC0000005 in WaveShell1-VST3 10.0_x64.vst3+0x1A2B read of 0x10".
// Allocation-free on purpose: it can run while the process is damaged.
inline int recordFault(EXCEPTION_POINTERS* info){
    const auto* record=info?info->ExceptionRecord:nullptr;
    const unsigned long code=record?record->ExceptionCode:0;
    // A C++ exception is an ordinary error for the caller, not a crash.
    if(code==0xE06D7363UL)return EXCEPTION_CONTINUE_SEARCH;
    const void* at=record?record->ExceptionAddress:nullptr;
    char module[MAX_PATH]="?";
    unsigned long long offset=0;
    HMODULE owner=nullptr;
    if(at&&GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                              static_cast<LPCSTR>(at),&owner)&&owner){
        GetModuleFileNameA(owner,module,MAX_PATH);
        offset=static_cast<unsigned long long>(reinterpret_cast<ULONG_PTR>(at)-reinterpret_cast<ULONG_PTR>(owner));
    }
    const char* base=std::strrchr(module,'\\');
    base=base?base+1:module;
    const char* access="";
    unsigned long long target=0;
    if(record&&code==EXCEPTION_ACCESS_VIOLATION&&record->NumberParameters>=2){
        access=record->ExceptionInformation[0]==0?" read of 0x":record->ExceptionInformation[0]==1?" write of 0x":" execute of 0x";
        target=static_cast<unsigned long long>(record->ExceptionInformation[1]);
    }
    if(*access)std::snprintf(faultBuffer(),640,"0x%08lX in %s+0x%llX%s%llX",code,base,offset,access,target);
    else std::snprintf(faultBuffer(),640,"0x%08lX in %s+0x%llX",code,base,offset);
    return EXCEPTION_EXECUTE_HANDLER;
}
// A thread of ours says what it is ("ui", "audio"); a thread that never did is one the plug-in made itself.
inline const char*& threadTag(){static thread_local const char* tag=nullptr;return tag;}
inline LONG WINAPI processFault(EXCEPTION_POINTERS* info){
    recordFault(info);
    const char* tag=threadTag();
    trace(std::string("PROCESS FAULT (not inside a guarded call, thread=")+(tag?tag:"plug-in own thread")+"): "+faultBuffer());
    // A thread the plug-in started for itself (timer, renderer) cannot be guarded from here. Ending the whole project because
    // of it is worse than losing that thread: park it for good and keep the audio running.
    if(!tag){trace("  that thread is parked; the project keeps running");for(;;)Sleep(INFINITE);}
    return EXCEPTION_EXECUTE_HANDLER;
}
// Only for the plug-in child process: names the crashing module in the trace before the process ends.
inline void installProcessFaultTrace(){SetUnhandledExceptionFilter(processFault);}
#if defined(_MSC_VER)
// Holds no C++ objects, which __try requires.
inline bool guardedImpl(void(*fn)(void*),void* context){
    __try{fn(context);return true;}
    __except(recordFault(GetExceptionInformation())){return false;}
}
#else
inline bool guardedImpl(void(*fn)(void*),void* context){fn(context);return true;}
#endif
#else
inline const char*& threadTag(){static thread_local const char* tag=nullptr;return tag;}
inline void installProcessFaultTrace(){}
inline bool guardedImpl(void(*fn)(void*),void* context){fn(context);return true;}
#endif

// Runs f and turns an access violation or other hardware fault inside a plug-in into false.
// The text of the fault is then in lastFault(). A C++ exception is reported the same way.
// The caller must treat anything the plug-in touched as unusable and must not destroy it.
template<class F> bool guarded(F&& f){
    using Fn=std::remove_reference_t<F>;
    struct Box{Fn* fn;bool threw;char what[200];} box{&f,false,{}};
    faultBuffer()[0]=0;
    const bool clean=guardedImpl([](void* p){
        auto& b=*static_cast<Box*>(p);
        try{(*b.fn)();}
        catch(const std::exception& e){b.threw=true;std::snprintf(b.what,sizeof(b.what),"C++ exception: %s",e.what());}
        catch(...){b.threw=true;std::snprintf(b.what,sizeof(b.what),"C++ exception");}
    },&box);
    if(box.threw){std::snprintf(faultBuffer(),640,"%s",box.what);return false;}
    return clean;
}
}
