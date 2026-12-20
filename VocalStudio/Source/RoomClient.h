#pragma once
#include "../Bridge/Channel.h"
#include <string>

// Only wet samples cross the process boundary. The audio thread never waits
// for the editor, the plugin, or the helper process.
struct RoomClient {
    using Channel=livebridge::Channel;
    HANDLE map=nullptr,work=nullptr,ready=nullptr,process=nullptr,job=nullptr;
    Channel* bus=nullptr;
    juce::File file;
    uint32_t id=0;
    std::vector<uint8_t> payload;
    int block=0,rate=0;
    uint32_t read=0;
    int offset=0,warmup=0,misses=0;
    bool failed=false;
    ~RoomClient(){close();}
    void close(){
        if(bus)InterlockedExchange(&bus->stop,1);
        if(work)SetEvent(work);
        if(process)WaitForSingleObject(process,350);
        if(bus)UnmapViewOfFile(bus);
        bus=nullptr;
        for(auto* h:{&process,&job,&ready,&work,&map})if(*h){CloseHandle(*h);*h=nullptr;}
    }
    void reset(){
        if(!bus)return;
        read=uint32_t(bus->submitted);offset=misses=0;warmup=2*block;
        InterlockedExchange(&bus->reset,1);SetEvent(work);
    }
    bool start(double sr,int n){
        if(n<1||n>livebridge::limit||!std::isfinite(sr)||sr<8000||sr>384000||payload.empty()||
           payload.size()>1024*1024||file.getFullPathName().length()>=1023)return false;
        if(bus&&process&&rate==int(sr)&&block==n&&!failed&&WaitForSingleObject(process,0)==WAIT_TIMEOUT){
            reset();return true;
        }
        close();failed=false;block=n;rate=int(sr);
        const auto exe=juce::File::getSpecialLocation(juce::File::currentExecutableFile).getSiblingFile("VocalRoom32.exe");
        if(!exe.existsAsFile())return false;
        const auto token=juce::Uuid().toString().toStdString();
        const auto key=std::string("Local\\VocalRoom")+token;
        map=CreateFileMappingA(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,sizeof(Channel),key.c_str());
        if(!map||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        bus=static_cast<Channel*>(MapViewOfFile(map,FILE_MAP_ALL_ACCESS,0,0,sizeof(Channel)));
        work=CreateEventA(nullptr,FALSE,FALSE,(key+"W").c_str());
        if(!work||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        ready=CreateEventA(nullptr,FALSE,FALSE,(key+"R").c_str());
        if(!bus||!ready||GetLastError()==ERROR_ALREADY_EXISTS)return false;
        bus->block=n;bus->rate=rate;bus->id=id;bus->length=uint32_t(payload.size());
        std::copy(payload.begin(),payload.end(),bus->bank);
        std::wstring path(file.getFullPathName().toWideCharPointer());
        if(path.size()>=1024)return false;
        std::copy(path.begin(),path.end(),bus->file);
        std::wstring app(exe.getFullPathName().toWideCharPointer());
        auto args=L"\""+app+L"\" "+std::wstring(token.begin(),token.end());
        job=CreateJobObjectW(nullptr,nullptr);
        JOBOBJECT_EXTENDED_LIMIT_INFORMATION info{};
        info.BasicLimitInformation.LimitFlags=JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        if(!job||!SetInformationJobObject(job,JobObjectExtendedLimitInformation,&info,sizeof(info)))return false;
        STARTUPINFOW si{};si.cb=sizeof(si);PROCESS_INFORMATION pi{};
        if(!CreateProcessW(app.c_str(),args.data(),nullptr,nullptr,FALSE,CREATE_SUSPENDED,nullptr,nullptr,&si,&pi))return false;
        process=pi.hProcess;
        const bool linked=AssignProcessToJobObject(job,process)&&ResumeThread(pi.hThread)!=DWORD(-1);
        CloseHandle(pi.hThread);
        if(!linked){TerminateProcess(process,1);return false;}
        HANDLE items[]={ready,process};
        if(WaitForMultipleObjects(2,items,FALSE,12000)!=WAIT_OBJECT_0||!bus->ready)return false;
        reset();return true;
    }
    bool render(juce::AudioBuffer<float>& z,int n){
        if(failed||!bus||n<=0||n>block)return false;
        // Only a helper that has exited ends this: a busy one (its window is opening) costs a few silent wet blocks, nothing more.
        if(process&&WaitForSingleObject(process,0)!=WAIT_TIMEOUT){failed=true;return false;}
        const auto seq=uint32_t(bus->submitted);
        const auto done=uint32_t(InterlockedCompareExchange(&bus->completed,0,0));
        if(seq-done>=livebridge::capacity){      // the helper is not keeping up: drop what is queued and try again next block
            read=done;offset=0;z.clear(0,n);++misses;return true;
        }
        if(seq-read>=livebridge::capacity){read=done;offset=0;}
        auto& b=bus->packets[seq%livebridge::capacity];
        b.size=n;
        for(int c=0;c<2;++c)std::copy_n(z.getReadPointer(c),n,b.input[c]);
        InterlockedIncrement(&bus->submitted);SetEvent(work);
        z.clear(0,n);
        int pos=std::min(warmup,n);warmup-=pos;
        while(pos<n){
            if(read==uint32_t(InterlockedCompareExchange(&bus->completed,0,0))){++misses;return true;}   // wet not ready yet: silence
            auto& pkt=bus->packets[read%livebridge::capacity];
            if(pkt.size<=offset||pkt.size>block)return false;
            const int size=std::min(n-pos,pkt.size-offset);
            for(int c=0;c<2;++c)z.copyFrom(c,pos,pkt.output[c]+offset,size);
            offset+=size;pos+=size;misses=0;
            if(offset==pkt.size){offset=0;++read;}
        }
        return true;
    }
};
