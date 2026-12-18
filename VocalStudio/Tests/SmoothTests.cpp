#include "Dsp.h"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <stdexcept>
void check(bool pass,const char* why){if(!pass)throw std::runtime_error(why);}
int main(){try{
    constexpr int delay=512;
    constexpr auto karaoke=vocal::monitorRoute(true,false,true,false,delay);
    constexpr auto quick=vocal::monitorRoute(true,true,true,false,delay);
    constexpr auto hold=vocal::monitorRoute(true,false,false,true,delay);
    constexpr auto exportRoute=vocal::monitorRoute(false,true,true,false,delay);
    static_assert(karaoke.wet&&karaoke.transition&&karaoke.pluginDelay==delay);
    static_assert(!quick.wet&&!quick.transition&&quick.pluginDelay==0);
    static_assert(!hold.wet&&hold.transition&&hold.pluginDelay==delay);
    static_assert(exportRoute.wet&&!exportRoute.transition&&exportRoute.pluginDelay==delay);
    for(int rate:{44100,48000,96000}){
        vocal::LiveTuneBlend transition;transition.prepare(rate);
        constexpr std::size_t latency=193;
        constexpr int block=64;
        const auto dry=[](int i){return i<0?0.f:.2f;};
        float prev=0,maxJump=0;
        for(int i=0;i<block*280;i++){
            const bool request=(i>=block*16&&i<block*72)||(i>=block*130&&i<block*195);
            if(i%block==0){
                const bool running=transition.beginBlock(request,latency);
                if(i==block*118||i==block*125)check(!running,"bypassed plugin keeps consuming CPU after fade");
            }
            float dl=0,dr=0;
            transition.capture(dry(i),-dry(i),dl,dr);
            check(std::abs(dl-dry(i-static_cast<int>(latency)))<.00001f,"dry and beat delay alignment");
            float l=dl*.5f,r=-l;
            transition.mix(dl,dr,l,r);
            if(i>static_cast<int>(2*latency))maxJump=std::max(maxJump,std::abs(l-prev));
            if(i==block*62)check(std::abs(l-.1f)<.00003f,"fully wet after ramp");
            if(i==block*125)check(std::abs(l-.2f)<.00003f,"fully dry after ramp");
            check(std::abs(l+r)<.00001f,"stereo stays linked");
            prev=l;
        }
        check(maxJump<.00012f,"hard step when switching Auto-Tune state");
        transition.reset();transition.beginBlock(false,latency);
        float a,b;transition.capture(.2f,.4f,a,b);check(a==0&&b==0,"no stale audio after reset");
    }
    vocal::VocalChain fx;fx.prepare(48000);
    auto p=vocal::preset(4);p.reverb=p.delay=0;fx.setParameters(p);
    for(int i=0;i<48000;++i){float l=.2f,r=l;fx.processAmbience(l,r);}
    p.reverb=.4f;p.delay=.3f;fx.setParameters(p);
    float l=.2f,r=l;fx.processAmbience(l,r);
    check(std::abs(l-.2f)<.002f,"reverb/delay must fade in, not jump");
    std::cout<<"PASS: aligned dry/wet, 25 ms switch, offline-independent DSP, ambient ramp at 44.1/48/96 kHz\n";
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
