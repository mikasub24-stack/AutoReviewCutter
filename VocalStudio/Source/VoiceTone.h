#pragma once
#include "Dsp.h"
#include <algorithm>
#include <cmath>

namespace vocal {
// Live "Màu giọng": a post-tuner tone curve and a gentle linked compressor
// on the monitored vocal only. All controls at 0 are an exact bypass, so
// existing V3/V4 sessions sound unchanged until the singer moves a slider.
// No lookahead, no pitch shifting, no allocation in process().
struct VoiceToneSettings {
    float lowDb=0;     // shelf around 140 Hz: negative removes boom
    float bodyDb=0;    // around 320 Hz: negative removes mud, positive adds warmth
    float frontDb=0;   // around 2 kHz: positive pushes the voice in front of the beat
    float clearDb=0;   // shelf from 7.5 kHz: positive adds air and clarity
    float smooth=0;    // 0..1 compressor amount: evens loud and soft words
    bool active() const noexcept {
        return std::abs(lowDb)>.01f||std::abs(bodyDb)>.01f||std::abs(frontDb)>.01f||std::abs(clearDb)>.01f||smooth>.001f;
    }
};
// Values fitted offline by rendering a dry male take through the V4 monitor
// path and matching the long-term band balance of the two reference clips.
inline VoiceToneSettings proVoiceTone() noexcept {return {-9.f,-2.5f,7.5f,5.f,.55f};}
// Matching V4 room for the same fit: wetter while singing (less ducking),
// longer tail and a short slap echo. Units follow the Hát screen sliders.
struct ProVoiceRoom {
    float longPercent=30,tailSeconds=2.4f,echoPercent=6,shortPercent=6,gluePercent=50,widthPercent=75;
    float duckPercent=55,preDelayMs=45,echoMs=280,echoRepeatPercent=30;
};

class VoiceTone {
public:
    void prepare(double sr) noexcept {
        rate=std::clamp(sr,8000.,192000.);
        attack=float(1.-std::exp(-1./(rate*.004)));
        release=float(1.-std::exp(-1./(rate*.090)));
        essUp=float(1.-std::exp(-1./(rate*.002)));
        hold=float(1.-std::exp(-1./(rate*.45)));
        essDown=float(1.-std::exp(-1./(rate*.040)));
        for(auto& c:ch)c.ess.configure(Biquad::bandPass,rate,std::min(6800.,rate*.33),1.2);
        now={};configure();reset();
    }
    void reset() noexcept {
        for(auto& c:ch){c.low.reset();c.body.reset();c.front.reset();c.clear.reset();c.ess.reset();c.essCut.reset();}
        level=0;essPower=widePower=0;gainDb=0;essAmount=0;before=after=0;match=1;
    }
    void setTarget(const VoiceToneSettings& s) noexcept {
        const auto finite=[](float v,float lo,float hi){return std::isfinite(v)?std::clamp(v,lo,hi):0.f;};
        target.lowDb=finite(s.lowDb,-12,6);target.bodyDb=finite(s.bodyDb,-9,6);
        target.frontDb=finite(s.frontDb,-6,12);target.clearDb=finite(s.clearDb,-6,12);
        target.smooth=finite(s.smooth,0,1);
    }
    void process(float& l,float& r) noexcept {
        if(--countdown<=0){countdown=64;glide();}
        if(!running)return;
        float x[2]{std::isfinite(l)?l:0.f,std::isfinite(r)?r:0.f};
        const float in=.5f*(x[0]*x[0]+x[1]*x[1]);
        for(int i=0;i<2;++i){auto& c=ch[i];x[i]=c.clear.tick(c.front.tick(c.body.tick(c.low.tick(x[i]))));}
        // Boosting presence and air also lifts "s" sounds. Pull back only the
        // sibilant band, only while it dominates, in proportion to the boost.
        if(essAmount>.001f){
            const float a=ch[0].ess.tick(x[0]),b=ch[1].ess.tick(x[1]);
            const float e=.5f*(a*a+b*b),w=.5f*(x[0]*x[0]+x[1]*x[1]);
            essPower+=(e-essPower)*(e>essPower?essUp:essDown);widePower+=(w-widePower)*(w>widePower?essUp:essDown);
            const float ratio=essPower/std::max(1.e-9f,widePower);
            const float cut=std::clamp((ratio-.18f)*2.5f,0.f,1.f)*essAmount;
            x[0]-=a*cut*.7f;x[1]-=b*cut*.7f;
        }
        if(now.smooth>.001f){
            const float p=.5f*(x[0]*x[0]+x[1]*x[1]);
            level+=(p-level)*(p>level?attack:release);
            const float db=10.f*std::log10(std::max(level,1.e-10f));
            const float ratio=1.f+4.f*now.smooth,over=db-threshold,knee=8.f;
            float gr=0;
            if(over>knee*.5f)gr=over*(1.f-1.f/ratio);
            else if(over>-knee*.5f)gr=(1.f-1.f/ratio)*(over+knee*.5f)*(over+knee*.5f)/(2.f*knee);
            const float g=dbToGain(-gr+now.smooth*4.5f);
            x[0]*=g;x[1]*=g;gainDb=-gr;
        }else gainDb=0;
        // Hold the monitored loudness: cutting boom or adding presence must
        // not make the voice quieter or louder in the phones. Slow, limited
        // to +-9 dB, and frozen in silence so breaths are not pumped up.
        const float out=.5f*(x[0]*x[0]+x[1]*x[1]);
        if(in>1.e-7f){before+=(in-before)*hold;after+=(out-after)*hold;}
        const float wanted=std::clamp(std::sqrt(std::max(before,1.e-12f)/std::max(after,1.e-12f)),.355f,2.82f);
        match+=(wanted-match)*hold;
        l=x[0]*match;r=x[1]*match;
    }
    float reductionDb() const noexcept {return -gainDb;}
    VoiceToneSettings current() const noexcept {return now;}
private:
    struct Side {Biquad low,body,front,clear,ess,essCut;} ch[2];
    VoiceToneSettings target{},now{};
    double rate=48000;
    float attack=.01f,release=.001f,essUp=.01f,essDown=.001f;
    float level=0,essPower=0,widePower=0,gainDb=0,essAmount=0,threshold=-26.f,hold=.001f,before=0,after=0,match=1;
    int countdown=0;bool running=false;
    static float step(float from,float to,float max){return from+std::clamp(to-from,-max,max);}
    void glide() noexcept {
        // About 0.25 dB per 64 samples: a full slider sweep settles in well
        // under a second without zipper noise.
        auto next=now;
        next.lowDb=step(now.lowDb,target.lowDb,.25f);next.bodyDb=step(now.bodyDb,target.bodyDb,.25f);
        next.frontDb=step(now.frontDb,target.frontDb,.25f);next.clearDb=step(now.clearDb,target.clearDb,.25f);
        next.smooth=step(now.smooth,target.smooth,.01f);
        const bool changed=next.lowDb!=now.lowDb||next.bodyDb!=now.bodyDb||next.frontDb!=now.frontDb||next.clearDb!=now.clearDb;
        now=next;
        if(changed)configure();
        const bool wasRunning=running;
        running=now.active()||target.active();
        if(!running&&wasRunning)reset();
        essAmount=std::clamp((std::max(0.f,now.frontDb)/12.f+std::max(0.f,now.clearDb)/9.f),0.f,1.f);
    }
    void configure() noexcept {
        for(auto& c:ch){
            c.low.configure(Biquad::lowShelf,rate,140,.70,now.lowDb);
            c.body.configure(Biquad::peak,rate,320,.90,now.bodyDb);
            c.front.configure(Biquad::peak,rate,std::min(2000.,rate*.3),.55,now.frontDb);
            c.clear.configure(Biquad::highShelf,rate,std::min(7500.,rate*.33),.70,now.clearDb);
        }
    }
};
}
