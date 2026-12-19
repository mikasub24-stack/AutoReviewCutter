#pragma once
#include "Dsp.h"
#include <algorithm>
#include <cmath>
#include <vector>

namespace vocal {
// Live "Màu giọng": a post-tuner tone curve and a gentle linked compressor
// on the monitored vocal only. All controls at 0 are an exact bypass, so
// existing V3/V4 sessions sound unchanged until the singer moves a slider.
// No lookahead, no pitch shifting, no allocation in process().
struct VoiceToneSettings {
    float lowDb=0;     // shelf below 120 Hz: negative removes boom
    float bodyDb=0;    // around 250 Hz: positive adds warmth and a little thickening drive, negative thins
    float frontDb=0;   // broad, around 1.7 kHz: positive pushes the voice in front of the beat
    float clearDb=0;   // shelf from 6 kHz plus a light exciter: positive adds air even on a dull mic
    float smooth=0;    // 0..1 compressor amount: evens loud and soft words
    float sweet=0;     // 0..1 "ngọt": tames the 2.5-5 kHz bite only when it flares, adds silky top
    float doubled=0;   // 0..1 "giọng đôi": two slightly drifting copies left and right for a thick, produced voice
    bool active() const noexcept {
        return std::abs(lowDb)>.01f||std::abs(bodyDb)>.01f||std::abs(frontDb)>.01f||std::abs(clearDb)>.01f||smooth>.001f||sweet>.001f||doubled>.001f;
    }
};
// Values fitted offline by rendering a dry male take through the V4 monitor
// path and matching the long-term band balance of the two reference clips.
inline VoiceToneSettings proVoiceTone() noexcept {return {-1.3f,.8f,1.5f,1.4f,.16f,.28f,0.f};}
// Matching V4 room for the same fit: wetter while singing (less ducking),
// longer tail and a short slap echo. Units follow the Hát screen sliders.
struct ProVoiceRoom {
    float longPercent=24,tailSeconds=2.1f,echoPercent=3,shortPercent=6,gluePercent=49,widthPercent=67;
    float duckPercent=74,preDelayMs=45,echoMs=235,echoRepeatPercent=18;
};

class VoiceTone {
public:
    void prepare(double sr) noexcept {
        rate=std::clamp(sr,8000.,192000.);
        attack=float(1.-std::exp(-1./(rate*.004)));
        release=float(1.-std::exp(-1./(rate*.090)));
        essUp=float(1.-std::exp(-1./(rate*.002)));
        hold=float(1.-std::exp(-1./(rate*.45)));
        biteUp=float(1.-std::exp(-1./(rate*.003)));
        biteDown=float(1.-std::exp(-1./(rate*.060)));
        biteSlow=float(1.-std::exp(-1./(rate*1.2)));
        essDown=float(1.-std::exp(-1./(rate*.040)));
        for(auto& c:ch){
            c.ess.configure(Biquad::bandPass,rate,std::min(6800.,rate*.33),1.2);
            c.exciteIn.configure(Biquad::bandPass,rate,std::min(3600.,rate*.3),.9);
            c.exciteOut.configure(Biquad::highPass,rate,std::min(6500.,rate*.34),.70);
            c.harsh.configure(Biquad::bandPass,rate,std::min(3400.,rate*.3),1.0);
        }
        line.assign(static_cast<std::size_t>(rate*.06)+4,0.f);
        drift[0]=float(2*pi*.73/rate);drift[1]=float(2*pi*.91/rate);
        for(auto& c:ch)c.dub.configure(Biquad::lowPass,rate,std::min(9000.,rate*.4),.70);
        now={};configure();reset();
    }
    void reset() noexcept {
        for(auto& c:ch){c.dub.reset();c.low.reset();c.body.reset();c.front.reset();c.honk.reset();c.clear.reset();c.bite.reset();c.silk.reset();c.harsh.reset();c.ess.reset();c.essCut.reset();c.exciteIn.reset();c.exciteOut.reset();}
        level=0;essPower=widePower=0;gainDb=0;essAmount=0;before=after=0;match=1;std::fill(line.begin(),line.end(),0.f);write=0;phase[0]=0;phase[1]=1.3f;bitePower=biteWide=biteCut=0;biteUsual=-1;
    }
    void setTarget(const VoiceToneSettings& s) noexcept {
        const auto finite=[](float v,float lo,float hi){return std::isfinite(v)?std::clamp(v,lo,hi):0.f;};
        target.lowDb=finite(s.lowDb,-12,6);target.bodyDb=finite(s.bodyDb,-9,6);
        target.frontDb=finite(s.frontDb,-6,12);target.clearDb=finite(s.clearDb,-6,12);
        target.smooth=finite(s.smooth,0,1);target.sweet=finite(s.sweet,0,1);target.doubled=finite(s.doubled,0,1);
    }
    void process(float& l,float& r) noexcept {
        if(--countdown<=0){countdown=64;glide();}
        if(!running)return;
        float x[2]{std::isfinite(l)?l:0.f,std::isfinite(r)?r:0.f};
        const float in=.5f*(x[0]*x[0]+x[1]*x[1]);
        for(int i=0;i<2;++i){
            auto& c=ch[i];
            float y=c.honk.tick(c.front.tick(c.body.tick(c.low.tick(x[i]))));
            // Warmth: a gentle drive (the level hold below keeps loudness), only when Dày is raised.
            if(drive>.001f){const float d=1.f+3.f*drive;y=y+(std::tanh(d*y)/d-y)*drive*1.6f;}
            // Air: new harmonics from the upper-mid band, kept above 6.5 kHz.
            if(excite>.001f){const float band=c.exciteIn.tick(y)*4.f;y+=c.exciteOut.tick(band/(1.f+std::abs(band)))*excite*.45f;}
            x[i]=c.silk.tick(c.bite.tick(c.clear.tick(y)));
        }
        // Dynamic bite control: only when the 2.5-5 kHz band jumps above the
        // voice (hard vowels, shouted notes) is part of that band pulled back.
        if(now.sweet>.001f){
            const float a=ch[0].harsh.tick(x[0]),b=ch[1].harsh.tick(x[1]);
            const float e=.5f*(a*a+b*b),w=.5f*(x[0]*x[0]+x[1]*x[1]);
            bitePower+=(e-bitePower)*(e>bitePower?biteUp:biteDown);biteWide+=(w-biteWide)*(w>biteWide?biteUp:biteDown);
            const float ratio=bitePower/std::max(1.e-9f,biteWide);
            if(w>1.e-6f){if(biteUsual<0)biteUsual=ratio;else biteUsual+=(ratio-biteUsual)*biteSlow;}
            // Cut only what rises more than ~3 dB above this singer's usual bite.
            const float want=std::clamp((ratio/std::max(1.e-6f,std::max(biteUsual,0.f))-2.f)*.5f,0.f,1.f)*now.sweet*.7f;
            biteCut+=(want-biteCut)*(want>biteCut?biteUp:biteDown);
            x[0]-=a*biteCut;x[1]-=b*biteCut;
        }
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
            const float ratio=1.f+6.f*now.smooth,over=db-threshold,knee=8.f;
            float gr=0;
            if(over>knee*.5f)gr=over*(1.f-1.f/ratio);
            else if(over>-knee*.5f)gr=(1.f-1.f/ratio)*(over+knee*.5f)*(over+knee*.5f)/(2.f*knee);
            const float g=dbToGain(-gr+now.smooth*4.5f);
            x[0]*=g;x[1]*=g;gainDb=-gr;
        }else gainDb=0;
        // Giọng đôi: two copies 17 and 26 ms late whose delay drifts slowly,
        // which detunes them by a few cents, panned apart. The centre voice is
        // untouched, so words stay clear while the voice gets thick and wide.
        if(!line.empty()){
            const std::size_t size=line.size();
            line[write]=.5f*(x[0]+x[1]);
            if(now.doubled>.001f){
                float copy[2];
                for(int k=0;k<2;++k){
                    phase[k]+=drift[k];if(phase[k]>float(2*pi))phase[k]-=float(2*pi);
                    const float ms=(k?26.f:17.f)+1.6f*std::sin(phase[k]);
                    const float back=float(rate*ms/1000.);
                    const auto whole=static_cast<std::size_t>(back);const float frac=back-float(whole);
                    const float a=line[(write+size-whole)%size],b=line[(write+size-whole-1)%size];
                    copy[k]=ch[k].dub.tick(a+(b-a)*frac);
                }
                const float g=.62f*now.doubled;
                x[0]+=g*(copy[0]-.35f*copy[1]);x[1]+=g*(copy[1]-.35f*copy[0]);
            }
            write=(write+1)%size;
        }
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
    struct Side {Biquad dub,low,body,front,honk,clear,bite,silk,harsh,ess,essCut,exciteIn,exciteOut;} ch[2];
    VoiceToneSettings target{},now{};
    double rate=48000;
    float attack=.01f,release=.001f,essUp=.01f,essDown=.001f;
    float biteUsual=.05f,biteSlow=.0001f,bitePower=0,biteWide=0,biteCut=0,biteUp=.01f,biteDown=.001f,drive=0,excite=0,level=0,essPower=0,widePower=0,gainDb=0,essAmount=0,threshold=-29.f,hold=.001f,before=0,after=0,match=1;
    std::vector<float> line;std::size_t write=0;float phase[2]{0,1.3f},drift[2]{0,0};
    int countdown=0;bool running=false;
    static float step(float from,float to,float max){return from+std::clamp(to-from,-max,max);}
    void glide() noexcept {
        // About 0.25 dB per 64 samples: a full slider sweep settles in well
        // under a second without zipper noise.
        auto next=now;
        next.lowDb=step(now.lowDb,target.lowDb,.25f);next.bodyDb=step(now.bodyDb,target.bodyDb,.25f);
        next.frontDb=step(now.frontDb,target.frontDb,.25f);next.clearDb=step(now.clearDb,target.clearDb,.25f);
        next.smooth=step(now.smooth,target.smooth,.01f);next.sweet=step(now.sweet,target.sweet,.01f);next.doubled=step(now.doubled,target.doubled,.01f);
        const bool changed=next.lowDb!=now.lowDb||next.bodyDb!=now.bodyDb||next.frontDb!=now.frontDb||next.clearDb!=now.clearDb||next.sweet!=now.sweet;
        now=next;
        if(changed)configure();
        const bool wasRunning=running;
        running=now.active()||target.active();
        if(!running&&wasRunning)reset();
        drive=std::clamp(now.bodyDb/6.f,0.f,1.f)*.5f;
        excite=std::clamp(now.clearDb/12.f+.6f*now.sweet,0.f,1.2f);
        essAmount=std::clamp((std::max(0.f,now.frontDb)/12.f+std::max(0.f,now.clearDb)/9.f),0.f,1.f);
    }
    void configure() noexcept {
        for(auto& c:ch){
            c.low.configure(Biquad::lowShelf,rate,120,.70,now.lowDb);
            c.body.configure(Biquad::peak,rate,250,.80,now.bodyDb);
            // Broad presence across 0.8-3.5 kHz, where a voice cuts through a
            // beat. Its bite is smoothed dynamically by Ngọt, not cut away.
            c.front.configure(Biquad::peak,rate,std::min(1700.,rate*.3),.55,now.frontDb);
            c.honk.configure(Biquad::peak,rate,1000,1.1,0.f);
            c.clear.configure(Biquad::highShelf,rate,std::min(6000.,rate*.33),.70,now.clearDb);
            // Sweet: silk far above the bite band. The bite itself is handled
            // dynamically below, so steady presence stays.
            c.bite.configure(Biquad::peak,rate,std::min(3800.,rate*.3),1.2,0.f);
            c.silk.configure(Biquad::highShelf,rate,std::min(12000.,rate*.4),.70,3.f*now.sweet);
        }
    }
};
}
