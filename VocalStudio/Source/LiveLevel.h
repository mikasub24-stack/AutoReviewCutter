#pragma once
#include "Dsp.h"

namespace vocal {
// The installed VST3 and its emergency in-process fallback share this core.
// No lookahead, noise gate, pitch shifting or per-block allocation.
class LiveLevel {
    struct Side {
        Biquad hp,weight,mud,low,clarity,sidechain,ess,edge,soft;
    } channel[2];
    struct Follower {
        float value=0,up=1,down=1;
        void setup(double sr,double a,double d){
            const auto coeff=[sr](double t){return float(1.-std::exp(-1./(sr*t)));};
            up=coeff(a);down=coeff(d);value=0;
        }
        float next(float x){return value+=(x-value)*(x>value?up:down);}
    } power,syllable,peak,essPower,harshPower,attenuation,smooth,level,ceiling,voiced,air,history,energy,peakCatch;
    static float unit(float x){return std::clamp(x,0.f,1.f);}
public:
    void prepare(double sr) noexcept {
        sr=std::clamp(sr,8000.,192000.);
        for(auto& b:channel){
            b.hp.configure(Biquad::highPass,sr,74,.71);
            b.weight.configure(Biquad::lowShelf,sr,212,.72,-1.25);
            b.low.configure(Biquad::lowPass,sr,620,.71);
            b.mud.configure(Biquad::peak,sr,262,.90,-2.8);
            b.clarity.configure(Biquad::peak,sr,2150,.82,1.05);
            b.sidechain.configure(Biquad::bandPass,sr,std::min(6270.,sr*.35),1.55);
            b.ess.configure(Biquad::peak,sr,std::min(6300.,sr*.35),1.2,-7.0);
            b.edge.configure(Biquad::bandPass,sr,std::min(3450.,sr*.29),1.1);
            b.soft.configure(Biquad::peak,sr,std::min(3350.,sr*.29),.85,-4.0);
        }
        power.setup(sr,.007,.025);syllable.setup(sr,.032,.068);
        peak.setup(sr,.003,.051);essPower.setup(sr,.003,.023);harshPower.setup(sr,.008,.030);
        attenuation.setup(sr,.002,.064);smooth.setup(sr,.005,.092);
        voiced.setup(sr,.007,.008);energy.setup(sr,.007,.008);history.setup(sr,.07,.80);
        air.setup(sr,.034,.006);peakCatch.setup(sr,.0009,.045);
        level.setup(sr,.068,.019);ceiling.setup(sr,.00086,.071);
        reset();
    }
    void reset() noexcept {
        for(auto& b:channel){
            b.low.reset();b.hp.reset();b.weight.reset();b.mud.reset();b.clarity.reset();
            b.sidechain.reset();b.ess.reset();b.edge.reset();b.soft.reset();
        }
        power.value=syllable.value=peak.value=essPower.value=harshPower.value=0;
        attenuation.value=smooth.value=ceiling.value=0;level.value=4.f;
        voiced.value=air.value=history.value=energy.value=peakCatch.value=0;
    }
    void process(float& l,float& r,bool externalColor=false,bool externalComp=false,bool externalDeEss=false) noexcept {
        float x[]{l,r};
        float wide=0,ess=0,edge=0,low=0;
        for(int j=0;j<2;++j){
            auto& b=channel[j];
            const float clean=std::isfinite(x[j])?std::clamp(x[j],-5.f,5.f):0.f;
            const float base=b.weight.tick(b.hp.tick(clean));
            const float internalMudCut=b.mud.tick(base);
            x[j]=externalColor?clean:b.clarity.tick(internalMudCut);
            const float h=b.sidechain.tick(x[j]),m=b.edge.tick(x[j]);
            const float lo=b.low.tick(x[j]);low+=lo*lo;
            wide+=x[j]*x[j];ess+=h*h;edge+=m*m;
        }
        const float weight=voiced.next(.5f*low);
        const float input=energy.next(.5f*wide);
        const float reference=history.next(input);
        // Only sustained unvoiced air is softened. Never gate a fading vowel.
        const float fraction=weight/std::max(1.e-11f,input);
        const float airDb=air.next(unit((.32f-fraction)*5.0f)*unit((.59f-input/std::max(reference,.0000001f))*3.f));
        const float inv=1.f/std::max(.0000001f,power.next(.5f*wide));
        const float s=attenuation.next(unit((essPower.next(.5f*ess)*inv-.027f)*4.8f));
        const float soft=smooth.next(unit((harshPower.next(.5f*edge)*inv-.16f)*2.65f));
        for(int j=0;j<2;++j){
            auto& b=channel[j];
            const float filteredEss=b.ess.tick(x[j]);
            if(!externalDeEss)x[j]+=(.23f+.77f*s)*(filteredEss-x[j]);
            x[j]+=soft*(b.soft.tick(x[j])-x[j]);
        }
        // Use a linked continuous slope, never open/close a threshold on quiet syllables.
        const float avg=syllable.next(.5f*(x[0]*x[0]+x[1]*x[1]));
        const float rmsDb=10.f*std::log10(std::max(1.e-10f,avg));
        const float goal=std::clamp((-21.8f-rmsDb)*.75f,-18.f,16.0f);
        const float internalLift=level.next(goal);
        const float lift=externalComp?std::clamp(internalLift,0.f,9.f):internalLift;
        const float body=peak.next(std::max(std::abs(x[0]),std::abs(x[1])));
        const float guard=ceiling.next(std::max(0.f,20.f*std::log10(std::max(body,.00001f)) + lift + 10.f));
        const float makeup=dbToGain(9.45f+lift-.73f*guard-(externalDeEss?0.f:2.7f*s)-17.f*airDb);
        const float fastPeak=peakCatch.next(std::max(std::abs(x[0]),std::abs(x[1]))*makeup);
        const float gain=makeup*std::min(1.f,.60f/std::max(.001f,fastPeak));
        l=x[0]*gain;r=x[1]*gain;
    }
};
}
