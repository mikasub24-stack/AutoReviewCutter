#include "Dsp.h"
#include <algorithm>
#include <cmath>
#include <limits>
namespace vocal {
float dbToGain(float db) noexcept { return std::pow(10.0f, std::clamp(db, -120.0f, 36.0f) / 20.0f); }
float gainToDb(float gain) noexcept { return 20.0f * std::log10(std::max(1.0e-6f, std::abs(gain))); }
VocalParameters preset(int i) noexcept {
    VocalParameters p;
    if (i == 1) { p.highPassHz=70; p.warmthDb=1; p.presenceDb=1.5f; p.ratio=2.5f; p.thresholdDb=-20; p.reverb=.16f; p.delay=.08f; p.delayMs=330;p.decaySeconds=1.8f;p.preDelayMs=32; }
    if (i == 2) { p.highPassHz=95; p.warmthDb=-3; p.presenceDb=3; p.thresholdDb=-22; p.ratio=4; p.makeupDb=4; p.deEss=.55f; p.reverb=.08f; p.delay=.06f; p.delayMs=190;p.decaySeconds=.85f;p.preDelayMs=18; }
    if (i == 3) { p.highPassHz=75; p.presenceDb=.5f; p.ratio=2; p.makeupDb=1; p.reverb=.06f;p.decaySeconds=.5f;p.preDelayMs=8; p.delay=0; }
    if(i==4){p.leveling=.7f;p.dynamicTame=.55f;p.reverbDuck=.65f;p.thresholdDb=-18;p.ratio=2.5f;p.makeupDb=1.5f;p.reverb=.09f;p.delay=.025f;p.delayMs=260;p.delayFeedback=.18f;p.decaySeconds=1.3f;p.preDelayMs=28;p.damping=.7f;p.width=.85f;}
    if(i==5){
        p.v3Color=.80f;p.ride=.80f;
        p.highPassHz=82;p.warmthDb=-2;p.presenceDb=2.2f;p.air=.31f;p.unmud=.31f;
        p.leveling=.62f;p.dynamicTame=.32f;p.thresholdDb=-23;p.ratio=2.55f;p.makeupDb=2.5f;p.deEss=.48f;
        p.shortReverb=.055f;p.reverb=.18f;p.delay=.025f;p.delayMs=175;p.delayFeedback=.14f;
        p.decaySeconds=1.65f;p.preDelayMs=52;p.damping=.59f;p.width=1.06f;
        p.glue=.42f;p.spread=.32f;p.distance=0;p.reverbDuck=.74f;
    }
    return p;
}
VocalParameters livePreset(bool useV4) noexcept {
    auto p=preset(5);
    p.liveLevel=true;
    // The monitor insert owns the transfer curve, EQ and de-esser.
    p.ratio=1.f;p.makeupDb=p.leveling=p.dynamicTame=p.deEss=0.f;
    p.air=p.unmud=p.presenceDb=p.warmthDb=0.f;
    if(useV4){
        // Same pre-tuner signal and one mic bus. The variation is post-tuner.
        p.liveV4=true;
        p.reverb=.265f;p.shortReverb=.055f;p.delay=.035f;
        p.decaySeconds=2.05f;p.glue=.51f;p.spread=.56f;p.reverbDuck=.79f;
    }
    return p;
}
void Biquad::configure(Type type, double sr, double hz, double q, double db) noexcept {
    sr = std::clamp(sr, 8000.0, 384000.0);
    hz = std::clamp(hz, 10.0, sr * .45);
    q = std::clamp(q, .1, 10.0);
    const double w = 2*pi*hz/sr, c = std::cos(w), s = std::sin(w), alpha = s/(2*q);
    const double A = std::pow(10.0, std::clamp(db,-24.0,24.0)/40.0);
    double n0=1,n1=0,n2=0,d0=1,d1=0,d2=0;
    if (type == highPass) { n0=(1+c)/2;n1=-(1+c);n2=n0;d0=1+alpha;d1=-2*c;d2=1-alpha; }
    if (type == lowPass) { n0=(1-c)/2;n1=1-c;n2=n0;d0=1+alpha;d1=-2*c;d2=1-alpha; }
    if (type == peak) { n0=1+alpha*A;n1=-2*c;n2=1-alpha*A;d0=1+alpha/A;d1=-2*c;d2=1-alpha/A; }
    if (type == bandPass) { n0=alpha;n1=0;n2=-alpha;d0=1+alpha;d1=-2*c;d2=1-alpha; }
    if (type == lowShelf) {
        const double a=s*std::sqrt(2.0), t=2*std::sqrt(A)*a/2;
        n0=A*((A+1)-(A-1)*c+t);n1=2*A*((A-1)-(A+1)*c);n2=A*((A+1)-(A-1)*c-t);
        d0=(A+1)+(A-1)*c+t;d1=-2*((A-1)+(A+1)*c);d2=(A+1)+(A-1)*c-t;
    }
    if (type == highShelf) {
        const double t=std::sqrt(2*A)*s;
        n0=A*((A+1)+(A-1)*c+t);n1=-2*A*((A-1)+(A+1)*c);n2=A*((A+1)+(A-1)*c-t);
        d0=(A+1)-(A-1)*c+t;d1=2*((A-1)-(A+1)*c);d2=(A+1)-(A-1)*c-t;
    }
    b0=n0/d0;b1=n1/d0;b2=n2/d0;a1=d1/d0;a2=d2/d0;
}
float Biquad::tick(float x) noexcept {
    if (!std::isfinite(x)) x=0;
    const double y=b0*x+z1;
    z1=b1*x-a1*y+z2;z2=b2*x-a2*y;
    if (std::abs(z1)<1e-25) z1=0;
    if (std::abs(z2)<1e-25) z2=0;
    return std::isfinite(y) ? static_cast<float>(y) : 0.0f;
}
void V3Tone::prepare(double rate) noexcept {
    for(auto& f:bands){
        f.low.configure(Biquad::peak,rate,205,1.16,-4.0);
        f.heart.configure(Biquad::peak,rate,605,.72,11.5);
        f.body.configure(Biquad::peak,rate,1200,1.05,1.45);
        f.diction.configure(Biquad::peak,rate,2350,.77,3.7);
        f.bite.configure(Biquad::bandPass,rate,std::min(3150.,rate*.31),1.2);
        f.hiss.configure(Biquad::bandPass,rate,std::min(6100.,rate*.39),1.65);
        f.drive.configure(Biquad::lowPass,rate,720,.72);
        f.returnBand.configure(Biquad::bandPass,rate,1590,.71);
    }
    auto a=[rate](double t){return static_cast<float>(1-std::exp(-1/(rate*t)));};
    rise=a(.003);fall=a(.064);slew=a(.018);reset();
}
void V3Tone::reset() noexcept {
    for(auto& f:bands){
        f.low.reset();f.heart.reset();f.body.reset();f.diction.reset();f.bite.reset();
        f.hiss.reset();f.drive.reset();f.returnBand.reset();
    }
    amount=voice=ess=edge=0;
}
void V3Tone::process(float& l,float& r,float target) noexcept {
    if(target==0 && amount==0)return;
    amount+=(target-amount)*slew;
    if(target==0&&amount<1e-5f){reset();return;}
    const float src[]{l,r};
    float airy[2],hard[2],toned[2];
    for(int k=0;k<2;++k){
        auto& f=bands[k];
        const float x=src[k];
        const float v=f.drive.tick(x);
        // Soft asymmetric parallel harmonics, band limited on both sides.
        // Causal equivalent of the reference's parallel vowel saturation.
        // Remove the small-signal linear part so the dry gain stays stable.
        const float bias=.3274774f;  // tanh(0.34)
        const float d=(std::tanh(16.f*v+.34f)-bias)*.069987f-v;
        // Work V3's last pass enriches sustained vowels with a level-
        // normalized parallel harmonic. Estimate body RMS causally from
        // the short running vocal envelope instead of the whole phrase.
        const float env=std::clamp(.62f*std::sqrt(std::max(0.f,voice))+.012f,.012f,.45f);
        const float n=std::clamp(v/env,-4.f,4.f);
        const float vowel=std::clamp((voice-.00003f)/.00026f,0.f,1.f)
            *(1.f-std::clamp((ess/std::max(voice,1.e-7f)-.055f)*3.f,0.f,.9f));
        const float enrichment=(std::tanh(1.15f*n+.30f)-.2913126f-.89f*n)*env;
        const float body=f.returnBand.tick(.57f*d+.48f*vowel*enrichment);
        toned[k]=f.diction.tick(f.body.tick(f.heart.tick(f.low.tick(x))))+body;
        airy[k]=f.hiss.tick(toned[k]);hard[k]=f.bite.tick(toned[k]);
    }
    auto update=[this](float& power,const float* a){
        const float value=.5f*(a[0]*a[0]+a[1]*a[1]);
        power+=(value-power)*(value>power?rise:fall);
    };
    update(voice,toned);update(ess,airy);update(edge,hard);
    const float base=std::max(1.e-7f,voice);
    const float sibilance=std::clamp((ess/base-.025f)*3.2f,0.f,.72f);
    const float hardEdge=std::clamp((edge/base-.14f)*1.12f,0.f,.50f);
    auto shape=[&](int k){
        const float y=toned[k]-sibilance*airy[k]-hardEdge*hard[k];
        return src[k]+amount*(y*.96f-src[k]);
    };
    l=shape(0);r=shape(1);
}
void V3Finish::prepare(double rate) noexcept {
    auto coeff=[rate](double seconds){return static_cast<float>(1.-std::exp(-1./(seconds*rate)));};
    fast=coeff(.003);slow=coeff(.019);track=coeff(.065);history=coeff(1.25);
    rise=coeff(.009);fall=coeff(.041);opening=coeff(.002);closing=coeff(.012);relax=coeff(.023);
    breathStart=static_cast<int>(.019*rate);breathFull=static_cast<int>(.055*rate);
    low.configure(Biquad::lowPass,rate,475,.70);
    bright.configure(Biquad::highPass,rate,1700,.72);
    increment=(rate>=32000.)?2.*pi*5730./rate:0.;
    for(auto& b:filters){
        b.cloud.configure(Biquad::peak,rate,315,.90,-2.5);
        b.definition.configure(Biquad::peak,rate,1880,.84,3.25);
        b.soften.configure(Biquad::peak,rate,std::min(5700.,rate*.36),.82,-3.2);
        b.focus.configure(Biquad::peak,rate,2600,.86,7.6);
        b.body.configure(Biquad::peak,rate,550,1.4,1.25);
        b.shine.configure(Biquad::highShelf,rate,std::min(8300.,rate*.35),.71,2.6);
        b.exciter.configure(Biquad::bandPass,rate,std::min(3850.,rate*.24),1.2);
        b.lower.configure(Biquad::highPass,rate,2900,.68);
        b.upper.configure(Biquad::lowPass,rate,5900,.68);
        b.airCut.configure(Biquad::highPass,rate,9640,.68);
        b.airCut2.configure(Biquad::highPass,rate,9140,.68);
        b.top.configure(Biquad::highPass,rate,std::min(7550.,rate*.35),.75);
    }
    reset();
}
void V3Finish::reset() noexcept {
    for(auto& b:filters){b.focus.reset();b.shine.reset();b.exciter.reset();b.top.reset();b.body.reset();b.lower.reset();b.upper.reset();b.airCut.reset();b.airCut2.reset();b.cloud.reset();b.definition.reset();b.soften.reset();}
    low.reset();bright.reset();
    lowPower=highPower=inputPower=envelope=reference=0;
    style=breath=smoothDb=clarity=amount=0;
    hold=0;phase=0;
}
void V3Finish::process(float detector,float& left,float& right,float mix,bool useV4) noexcept {
    if(mix<=0.f&&amount==0.f)return;
    const auto unit=[](float a){return std::clamp(a,0.f,1.f);};
    amount+=(unit(mix*1.25f)-amount)*relax;
    if(mix<=0.f&&amount<1.e-5f){reset();return;}
    style+=((useV4?1.f:0.f)-style)*relax;
    if(!useV4&&style<1.e-5f)style=0;
    const float bass=low.tick(detector),high=bright.tick(detector);
    inputPower+=(detector*detector-inputPower)*fast;
    lowPower+=(bass*bass-lowPower)*fast;
    highPower+=(high*high-highPower)*fast;
    reference+=(inputPower-reference)*(inputPower>reference?track:history);
    const float inv=1.f/std::max(1.e-10f,inputPower);
    const float lower=lowPower*inv,upper=highPower*inv;
    // Require a sustained unvoiced interval below the recent phrase level.
    // Pass the onset of a consonant and reopen immediately on a voiced vowel.
    const float air=unit((.39f-lower)*5.9f)*unit((upper-.22f)*4.5f);
    const float quiet=unit((.52f-inputPower/std::max(reference,1.e-8f))*3.1f);
    if(air>.29f && inputPower>1.e-9f)hold=std::min(hold+1,breathFull);
    else hold=std::max(0,hold-4);
    const float sustained=unit(float(hold-breathStart)/float(breathFull-breathStart));
    const float wanted=air*quiet*sustained*(1.f-.80f*unit((upper-.81f)*8.f));
    breath+=(wanted-breath)*(wanted>breath?closing:(lower>.40f?opening:relax));

    // Follow a syllable on a shorter timescale than the backing-track rider.
    const float power=.5f*(left*left+right*right);
    envelope+=(power-envelope)*slow;
    const float voiced=unit((lower-.07f)*4.2f)*unit((inputPower-.0000025f)*40000.f);
    const float goal=std::clamp((-25.f-10.f*std::log10(std::max(envelope,1.e-10f)))*.49f,-4.5f,4.2f);
    const float shapedGoal=goal+style*std::clamp(.39f*goal,-1.25f,1.55f);
    const float target=shapedGoal>0.f?shapedGoal*voiced:shapedGoal;
    smoothDb+=(target-smoothDb)*(target<smoothDb?rise:fall);
    const float gain=dbToGain(amount*(smoothDb-15.f*breath));
    // Open the presence band only on voiced audio lacking upper harmonics.
    // Never excite a breath or sibilant. Bound the nonlinear branch by level.
    const float desired=voiced*unit((.13f-upper)*10.f);
    clarity+=(desired-clarity)*(desired>clarity?rise:opening);
    const float scale=.007f+.08f*std::sqrt(std::max(0.f,envelope));
    // Restore a small high-frequency return on band-limited voices.
    // Reject the difference sideband and attenuate on consonants.
    phase+=increment;if(phase>=2.*pi)phase-=2.*pi;
    const float carrier=increment>0.?static_cast<float>(std::sin(phase)):0.f;
    auto shape=[&](FilterBank& b,float x){
        const float mid=b.body.tick(x);
        const float brightened=b.shine.tick(b.focus.tick(mid));
        const float z=std::clamp(b.exciter.tick(x)/scale,-2.f,2.f);
        const float sheen=b.top.tick(scale*(z*z/(1.f+.55f*z*z)));
        const float highBand=b.upper.tick(b.lower.tick(brightened));
        const float airReturn=b.airCut2.tick(b.airCut.tick(highBand*carrier));
        const float polished=x+amount*clarity*(brightened-x+1.25f*sheen+1.55f*airReturn);
        if(style>0.f){
            // Hold soft vowels in the centre. Ease off on breaths, fricatives
            // and bright notes instead of applying a fixed high shelf.
            const float vowel=clarity*(1.f-breath);
            const float lean=b.cloud.tick(polished);
            const float open=b.definition.tick(lean);
            const float crisp=lean+vowel*(open-lean);
            const float soft=b.soften.tick(crisp);
            const float balance=crisp+unit((upper-.085f)*5.f)*(soft-crisp);
            return gain*(polished+style*(balance-polished));
        }
        return gain*polished;
    };
    left=shape(filters[0],left);right=shape(filters[1],right);
}

void VoiceRide::prepare(double rate) noexcept {
    auto a=[rate](double t){return static_cast<float>(1-std::exp(-1/(rate*t)));};
    attack=a(.010);release=a(.090);average=a(.135);up=a(.12);down=a(.060);reset();
}
float VoiceRide::next(float l,float r,float ml,float mr,float mix,bool useV4) noexcept {
    if(!std::isfinite(mix)||mix<=0){
        if(boost==0)return 1;
        boost-=boost*down;
        if(boost<1e-5f)reset();
        return 1+boost;
    }
    auto energy=[](float a,float b){
        const float e=.5f*(a*a+b*b);
        return std::isfinite(e)?std::min(e,16.f):0.f;
    };
    const float power=energy(l,r);
    voice+=(power-voice)*average;
    music+=(energy(ml,mr)-music)*average;
    activity+=(power-activity)*(power>activity?attack:release);
    const float gate=std::clamp((activity-.000025f)/.00022f,0.f,1.f)
                    *std::clamp((music-.00001f)/.00014f,0.f,1.f);
    const float wanted=std::clamp(std::sqrt((useV4?3.f:1.95f)*music/std::max(voice,.0001f))-1.f,0.f,useV4?1.50f:.995f);
    const float target=gate*std::min(1.f,mix)*wanted;
    boost+=(target-boost)*(target>boost?up:down);
    return 1+boost;
}
void V3DirectLevel::prepare(double rate) noexcept {
    const auto rateCoef=[rate](double seconds){return static_cast<float>(1-std::exp(-1/(std::max(8000.0,rate)*seconds)));};
    blend=rateCoef(.085);rise=rateCoef(.008);fall=rateCoef(.10);
    up=rateCoef(.10);down=rateCoef(.035);reset();
}
float V3DirectLevel::next(float l,float r,float amount) noexcept {
    if(!std::isfinite(l)||!std::isfinite(r)||!std::isfinite(amount)||amount<=0.f){reset();return 1.f;}
    const float absPeak=std::max(std::abs(l),std::abs(r));
    const float power=std::min(.5f*(l*l+r*r),4.f);
    level+=(power-level)*blend;
    peak+=(absPeak-peak)*(absPeak>peak?rise:fall);
    const float gate=std::clamp((level-.000022f)/.00023f,0.f,1.f);
    // Raise the softer sustained direct vocal without using input gain:
    // it would otherwise push the FabFilter compressor harder.
    const float target=std::clamp(.215f/std::sqrt(std::max(level,.00002f))-1.f,0.f,2.80f)
        *gate*std::clamp(amount,0.f,1.f);
    boost+=(target-boost)*(target>boost?up:down);
    const float cap=std::max(1.f,.53f/std::max(.001f,std::max(peak,absPeak)));
    return std::min(1.f+boost,cap);
}
void Delay::prepare(double sr, double seconds) { data.assign(std::max<std::size_t>(4,static_cast<std::size_t>(sr*seconds)+2),0);cursor=0; }
void Delay::reset() noexcept { std::fill(data.begin(),data.end(),0.0f);cursor=0; }
float Delay::tap(std::size_t n) const noexcept { if(data.empty()) return 0; n=std::clamp<std::size_t>(n,1,data.size()-1);return data[(cursor+data.size()-n)%data.size()]; }
void Delay::push(float x) noexcept { if(data.empty())return;data[cursor]=std::isfinite(x)?x:0;cursor=(cursor+1)%data.size(); }
// Schroeder all-pass: store x + g*y, not x + g*delayed.
// The latter adds frequency-dependent gain instead of only diffusing phase.
float Delay::diffuse(float sample,std::size_t samples) noexcept {
    const float output=tap(samples)-.5f*sample;
    push(sample+.5f*output);
    return output;
}
void NoiseExpander::prepare(double rate) noexcept {
    const auto alpha=[rate](double seconds){return static_cast<float>(1-std::exp(-1/(std::max(1.0,rate)*seconds)));};
    detectorRise=alpha(.001);detectorFall=alpha(.085);open=alpha(.0015);close=alpha(.135);reset();
}
void NoiseExpander::process(float& l,float& r,float strength) noexcept {
    strength=std::isfinite(strength)?std::clamp(strength,0.0f,1.0f):0.0f;
    if(strength==0&&amount==0)return;
    const float instant=std::max(std::isfinite(l)?std::abs(l):0.0f,std::isfinite(r)?std::abs(r):0.0f);
    peak+=(instant-peak)*(instant>peak?detectorRise:detectorFall);
    amount+=(strength-amount)*close;
    const float t=std::clamp((peak-.0025f)/(.014f-.0025f),0.0f,1.0f);
    const float target=1.0f-.75f*amount*(1.0f-t*t*(3.0f-2.0f*t));
    gain+=(target-gain)*(target>gain?open:close);
    if(strength==0&&amount<1e-5f&&std::abs(gain-1)<1e-5f){reset();return;}
    l*=gain;r*=gain;
}
void LiveTuneBlend::prepare(double rate) {
    for(auto& channel:dry)channel.prepare(rate,2.1);
    step=static_cast<float>(1/std::max(1.0,rate*.025));
    reset();
}
void LiveTuneBlend::reset() noexcept {
    gain=0; warm=latency=readySamples=0; running=requested=false;
}
bool LiveTuneBlend::beginBlock(bool wet,std::size_t delayFrames) noexcept {
    latency=delayFrames;requested=wet;
    if(wet&&!running)warm=latency;
    if(!wet)warm=0;
    running=wet||gain>0;
    return running;
}
void LiveTuneBlend::capture(float dryL,float dryR,float& alignedL,float& alignedR) noexcept {
    alignedL=latency?(readySamples>=latency?dry[0].tap(latency):0):dryL;
    alignedR=latency?(readySamples>=latency?dry[1].tap(latency):0):dryR;
    dry[0].push(dryL);dry[1].push(dryR);
    if(readySamples<dry[0].capacity())++readySamples;
}
void LiveTuneBlend::mix(float alignedL,float alignedR,float& left,float& right) noexcept {
    if(warm>0){--warm;left=alignedL;right=alignedR;return;}
    gain=requested?std::min(1.0f,gain+step):std::max(0.0f,gain-step);
    if(gain==0){left=alignedL;right=alignedR;return;}
    if(gain<1){left=alignedL+(left-alignedL)*gain;right=alignedR+(right-alignedR)*gain;}
}
WetRoomMix roomMix(float activity,float glue,float spread,float distance) noexcept {
    const auto unit=[](float x){return std::isfinite(x)?std::clamp(x,0.f,1.f):0.f;};
    activity=unit(activity);glue=unit(glue);spread=unit(spread);distance=unit(distance);
    WetRoomMix mix;
    mix.shortGain=(1+.25f*distance)*(1-.12f*glue*activity);
    mix.longGain=(1+.20f*distance)*(1+glue*(.16f-.53f*activity));
    mix.echoGain=1-.24f*glue*activity;
    mix.direct=1-.165f*distance;
    mix.side=1+.60f*spread;
    mix.wetTone=glue;
    return mix;
}
void VocalChain::prepare(double sr) {
    rate=std::clamp(sr,8000.0,384000.0);
    mixStrip.prepare(rate);v3.prepare(rate);finish.prepare(rate);
    for(int i=0;i<2;++i){
        lofiHigh[i].configure(Biquad::highPass,rate,330,.707);
        lofiLow[i].configure(Biquad::lowPass,rate,3200,.707);
        airShelf[i].configure(Biquad::highShelf,rate,std::min(9500.0,rate*.32),.707,3.5);
        essSense[i].configure(Biquad::bandPass,rate,std::min(6900.0,rate*.32),1.35);
        lowMud[i].configure(Biquad::peak,rate,335,.88,-3.5);
        wetMud[i].configure(Biquad::peak,rate,310,.8,-3.0);
    }
    for(auto& c:channels) { c.echo.prepare(rate,2.01);c.preDelay.prepare(rate,.15);for(auto& d:c.comb)d.prepare(rate,.06);for(auto& d:c.allpass)d.prepare(rate,.009); }
    airDetectAttack=static_cast<float>(1-std::exp(-1/(rate*.004)));
    airDetectRelease=static_cast<float>(1-std::exp(-1/(rate*.075)));
    attack=static_cast<float>(std::exp(-1/(rate*.005)));release=static_cast<float>(std::exp(-1/(rate*.090)));essRelease=static_cast<float>(std::exp(-1/(rate*.045)));
    controlRate=static_cast<float>(1-std::exp(-1/(rate*.02)));
    for(auto& b:liveBands){
        b.chest.configure(Biquad::peak,rate,596,.84,4.7);
        b.note.configure(Biquad::peak,rate,1160,.84,3.1);
        b.focus.configure(Biquad::peak,rate,2200,.86,2.3);
        b.air.configure(Biquad::highShelf,rate,std::min(5300.,rate*.32),.76,2.25);
    }
    powerRate=static_cast<float>(1-std::exp(-1/(rate*.05)));levelUp=static_cast<float>(1-std::exp(-1/(rate*.7)));levelDown=static_cast<float>(1-std::exp(-1/(rate*.08)));tameAttack=static_cast<float>(1-std::exp(-1/(rate*.005)));tameRelease=static_cast<float>(1-std::exp(-1/(rate*.12)));roomAttack=static_cast<float>(1-std::exp(-1/(rate*.01)));roomRelease=static_cast<float>(1-std::exp(-1/(rate*.18)));
    for(auto& c:channels) {
        c.colorBody.configure(Biquad::lowShelf,rate,390,.707,3.2);
        c.colorEdge.configure(Biquad::peak,rate,3100,1.05,-3.8);
        c.colorBandIn.configure(Biquad::bandPass,rate,520,.64);
        c.colorBandOut.configure(Biquad::lowPass,rate,1900,.707);
        c.colorTailLow.configure(Biquad::highPass,rate,155,.707);
        c.colorTailHigh.configure(Biquad::lowPass,rate,5100,.707);
        c.v3BloomLow.configure(Biquad::highPass,rate,350,.707);
        c.v3BloomHigh.configure(Biquad::lowPass,rate,5600,.707);
        // Filter the returns, never the direct voice or Antares input.
        c.roomLow.configure(Biquad::highPass,rate,160,.707);
        c.roomHigh.configure(Biquad::lowPass,rate,6500,.707);
        c.echoLow.configure(Biquad::highPass,rate,210,.707);
        c.echoHigh.configure(Biquad::lowPass,rate,4400,.707);
        c.shortLow.configure(Biquad::highPass,rate,200,.707);
        c.shortHigh.configure(Biquad::lowPass,rate,5200,.707);
        constexpr double roomTimes[]{.0127,.0181,.0233};
        const double stereoOffset=&c==&channels[1]?.0014:0;
        for(std::size_t j=0;j<c.shortComb.size();++j){
            const double seconds=roomTimes[j]+stereoOffset;
            c.shortComb[j].prepare(rate,.028);
            c.shortSamples[j]=static_cast<std::size_t>(rate*seconds);
            c.shortFeedback[j]=static_cast<float>(std::pow(.001,seconds/.44));
        }
    }
    setParameters(p);reset();
}
void VocalChain::reset() noexcept {
    for(auto& b:liveBands){b.chest.reset();b.note.reset();b.focus.reset();b.air.reset();}
    dryPrimed=ambiencePrimed=false;colorNow=0;wetPeak=0;lofiNow=liveStyle=0;mixStrip.reset();v3.reset();finish.reset();
    for(int i=0;i<2;++i){lofiHigh[i].reset();lofiLow[i].reset();airShelf[i].reset();essSense[i].reset();lowMud[i].reset();wetMud[i].reset();}
    airNow=unmudNow=glueNow=spreadNow=distanceNow=essSensePower=airWidePower=0;
    envelope=essEnvelope=reduction=0;compression=1;levelPower=levelDb=harshPower=harshGain=roomPower=0;levelAmount=tameAmount=duckAmount=0;
    for(auto& c:channels){ c.high.reset();c.warmth.reset();c.presence.reset();c.ess.reset();c.tame.reset();c.harsh.reset();c.colorBody.reset();c.colorEdge.reset();c.colorBandIn.reset();c.colorBandOut.reset();c.colorTailLow.reset();c.colorTailHigh.reset();c.shortLow.reset();c.shortHigh.reset();c.v3BloomLow.reset();c.v3BloomHigh.reset();for(auto& d:c.shortComb)d.reset();c.roomLow.reset();c.roomHigh.reset();c.echoLow.reset();c.echoHigh.reset();c.echo.reset();c.preDelay.reset();for(auto& d:c.comb)d.reset();for(auto& d:c.allpass)d.reset();c.damping.fill(0); }
}
void VocalChain::setParameters(const VocalParameters& value) noexcept {
    p=value;
    const auto amount=[](float v){return std::isfinite(v)?std::clamp(v,0.f,1.f):0.f;};
    p.bodyLift=amount(p.bodyLift);p.nasalCut=amount(p.nasalCut);p.edgeCut=amount(p.edgeCut);p.lofi=amount(p.lofi);
    p.v3Color=amount(p.v3Color);p.air=amount(p.air);p.unmud=amount(p.unmud);p.glue=amount(p.glue);p.spread=amount(p.spread);p.distance=amount(p.distance);
    // Apply a reversible starting curve without overwriting personal controls.
    // Keep the existing high-pass and per-user EQ, gain, de-esser and Antares.
    if(p.preparedEq){
        p.bodyLift=std::max(p.bodyLift,.30f);
        p.nasalCut=std::max(p.nasalCut,.34f);
        p.edgeCut=std::max(p.edgeCut,.38f);
    }
    p.ratio=std::clamp(p.ratio,1.0f,12.0f);p.deEss=std::clamp(p.deEss,0.0f,1.0f);p.reverb=std::clamp(p.reverb,0.0f,.4f);p.delay=std::clamp(p.delay,0.0f,.3f);
    p.shortReverb=std::isfinite(p.shortReverb)?std::clamp(p.shortReverb,0.0f,.3f):0.0f;
    p.decaySeconds=std::clamp(p.decaySeconds,.3f,4.0f);p.damping=std::clamp(p.damping,.05f,.95f);p.width=std::clamp(p.width,0.0f,1.5f);p.delayFeedback=std::clamp(p.delayFeedback,0.0f,.65f);p.deharsh=std::clamp(p.deharsh,0.0f,1.0f);
    p.leveling=std::clamp(p.leveling,0.0f,1.0f);p.dynamicTame=std::clamp(p.dynamicTame,0.0f,1.0f);p.reverbDuck=std::clamp(p.reverbDuck,0.0f,1.0f);p.studioColor=std::isfinite(p.studioColor)?std::clamp(p.studioColor,0.0f,1.0f):0;
    preDelaySamples=static_cast<std::size_t>(rate*std::clamp(p.preDelayMs,0.0f,100.0f)/1000);
    constexpr double combTimes[]{.0199,.0239,.0297,.0313,.0371,.0411,.0437,.0531};for(std::size_t j=0;j<roomFeedback.size();++j)roomFeedback[j]=static_cast<float>(std::pow(.001,combTimes[j]/p.decaySeconds));
    preGain=dbToGain(p.inputDb);makeup=dbToGain(p.makeupDb);
    delaySamples=static_cast<std::size_t>(rate*std::clamp(p.delayMs,40.0f,1500.0f)/1000);
    for(auto& c:channels) { c.high.configure(Biquad::highPass,rate,p.highPassHz,.707);c.warmth.configure(Biquad::lowShelf,rate,240,.707,p.warmthDb);c.presence.configure(Biquad::peak,rate,3200,.8,p.presenceDb);c.ess.configure(Biquad::bandPass,rate,std::min(6800.0,rate*.35),1.1);c.tame.configure(Biquad::lowPass,rate,14000-9000*p.deharsh,.707);c.harsh.configure(Biquad::bandPass,rate,std::min(3500.0,rate*.3),.75); }
}
void VocalChain::process(float& left,float& right) noexcept {processDry(left,right);processAmbience(left,right);}
void VocalChain::processDry(float& left, float& right) noexcept {
    if(p.bypass) return;
    if(!dryPrimed){gainNow=preGain;makeupNow=makeup;dryPrimed=true;}
    else{gainNow+=(preGain-gainNow)*controlRate;makeupNow+=(makeup-makeupNow)*controlRate;}
    float x[2]={left*gainNow,right*gainNow}, ess[2]={0,0};
    for(int i=0;i<2;++i) { auto& c=channels[static_cast<std::size_t>(i)];x[i]=c.presence.tick(c.warmth.tick(c.high.tick(x[i]))); }
    levelAmount+=(p.leveling-levelAmount)*controlRate;tameAmount+=(p.dynamicTame-tameAmount)*controlRate;
    const float power=static_cast<float>(std::min(16.0,(static_cast<double>(x[0])*x[0]+static_cast<double>(x[1])*x[1])*.5));levelPower+=(power-levelPower)*powerRate;
    if(levelAmount>1e-6f||std::abs(levelDb)>1e-5f){const float db=10*std::log10(std::max(1e-12f,levelPower));const float target=db>-40?std::clamp(-22-db,-6.0f,4.0f)*levelAmount:0;const float speed=p.leveling<=0?controlRate:(target<levelDb?levelDown:levelUp);levelDb+=(target-levelDb)*speed;const float gain=dbToGain(levelDb);x[0]*=gain;x[1]*=gain;}else levelDb=0;
    if(tameAmount>1e-6f||harshGain>1e-6f){float band[2]={channels[0].harsh.tick(x[0]),channels[1].harsh.tick(x[1])};const float energy=std::min(16.0f,(band[0]*band[0]+band[1]*band[1])*.5f);harshPower+=(energy-harshPower)*powerRate;const float wide=std::max(1e-12f,levelPower*dbToGain(levelDb*2));const float target=wide>1e-5f?std::clamp((harshPower/wide-.18f)*1.3f,0.0f,.55f)*tameAmount:0;harshGain+=(target-harshGain)*(target>harshGain?tameAttack:tameRelease);x[0]-=band[0]*harshGain;x[1]-=band[1]*harshGain;}else harshGain=0;
    for(int i=0;i<2;++i)ess[i]=channels[static_cast<std::size_t>(i)].ess.tick(x[i]);
    const float peak=std::max(std::abs(x[0]),std::abs(x[1]));
    envelope=peak>envelope ? attack*envelope+(1-attack)*peak : release*envelope+(1-release)*peak;
    const float over=gainToDb(envelope)-std::clamp(p.thresholdDb,-48.0f,0.0f), knee=6;
    float gr=0;
    if(over>knee/2) gr=over*(1-1/p.ratio);
    else if(over>-knee/2) gr=(1-1/p.ratio)*(over+knee/2)*(over+knee/2)/(2*knee);
    const float desired=dbToGain(-gr);
    compression=desired<compression ? attack*compression+(1-attack)*desired : release*compression+(1-release)*desired;
    reduction=-gainToDb(compression);
    const float essPeak=std::max(std::abs(ess[0]),std::abs(ess[1]));
    essEnvelope=std::max(essPeak,essRelease*essEnvelope);
    const float deEss=std::clamp((essEnvelope-.035f)*6,0.0f,.85f)*p.deEss;
    for(int i=0;i<2;++i){auto& channel=channels[static_cast<std::size_t>(i)];float value=(x[i]-ess[i]*deEss)*compression*makeupNow;value=value*(1-p.deharsh*.5f)+channel.tame.tick(value)*p.deharsh*.5f;if(i==0)left=value;else right=value;}
}
void VocalChain::processAmbience(float& left,float& right,bool openRoom,float* roomL,float* roomR) noexcept {
    wetPeak=0;
    if(roomL)*roomL=0;if(roomR)*roomR=0;
    if(p.bypass)return;
    mixStrip.process(left,right,p.bodyLift,p.nasalCut,p.edgeCut);
    airNow+=(p.air-airNow)*controlRate;unmudNow+=(p.unmud-unmudNow)*controlRate;
    glueNow+=(p.glue-glueNow)*controlRate;spreadNow+=(p.spread-spreadNow)*controlRate;distanceNow+=(p.distance-distanceNow)*controlRate;
    if(p.air==0&&airNow<1e-6f)airNow=0;
    if(p.unmud==0&&unmudNow<1e-6f)unmudNow=0;
    const float a=essSense[0].tick(left),b=essSense[1].tick(right);
    auto follow=[this](float& mem,float level){mem+=(level-mem)*(level>mem?airDetectAttack:airDetectRelease);};
    follow(essSensePower,.5f*(a*a+b*b));follow(airWidePower,.5f*(left*left+right*right));
    const float ratioEss=essSensePower/std::max(1e-9f,airWidePower);
    const float airy=airNow*(1-std::clamp((ratioEss-.25f)*1.7f,0.f,1.f));
    auto shapeAir=[&](float x,int i){x+=(lowMud[i].tick(x)-x)*unmudNow;return x+(airShelf[i].tick(x)-x)*airy;};
    left=shapeAir(left,0);right=shapeAir(right,1);
    lofiNow+=(p.lofi-lofiNow)*controlRate;
    auto texture=[this](float x,int i){
        const float band=lofiLow[i].tick(lofiHigh[i].tick(x));
        return x+(1.2f*band/(1.f+1.1f*band*band)-x)*lofiNow*.84f;
    };
    left=texture(left,0);right=texture(right,1);
    if(!ambiencePrimed){if(p.liveLevel)liveStyle=p.liveV4?1.f:0.f;reverbNow=p.reverb;shortNow=p.shortReverb;delayNow=p.delay;roomFeedbackNow=roomFeedback;ambiencePrimed=true;}
    else{reverbNow+=(p.reverb-reverbNow)*controlRate;shortNow+=(p.shortReverb-shortNow)*controlRate;delayNow+=(p.delay-delayNow)*controlRate;
        for(std::size_t j=0;j<roomFeedback.size();++j)roomFeedbackNow[j]+=(roomFeedback[j]-roomFeedbackNow[j])*controlRate;
    }
    // Post-tuner color only. No lookahead, pitch shifting, dry duplicate, or changes to the raw WAV.
    colorNow+=(p.studioColor-colorNow)*controlRate;
    if(p.studioColor==0&&colorNow>0&&colorNow<1e-5f){
        colorNow=0;
        for(auto& c:channels){
            c.colorBody.reset();c.colorEdge.reset();c.colorBandIn.reset();c.colorBandOut.reset();c.colorTailLow.reset();c.colorTailHigh.reset();
        }
    }
    auto color=[this](Channel& c,float x) noexcept {
        const float shaped=c.colorEdge.tick(c.colorBody.tick(x));
        const float band=c.colorBandIn.tick(x);
        const float bend=c.colorBandOut.tick(band/(1+.85f*band*band)-band);
        return x+(shaped*.958f+bend*.18f-x)*colorNow;
    };
    if(colorNow>0){left=color(channels[0],left);right=color(channels[1],right);}
    if(p.liveLevel){
        // Morph the *single* post-insert signal, retaining the already levelled
        // input for the room send. No V3 breath attenuation on soft words.
        const float target=p.liveV4?1.f:0.f;
        liveStyle+=(target-liveStyle)*controlRate;
        if(std::abs(target-liveStyle)<1.e-5f)liveStyle=target;
        auto body=[](LiveBand& b,float x){
            return .928f*b.air.tick(b.focus.tick(b.note.tick(b.chest.tick(x))));
        };
        const float l4=body(liveBands[0],left),r4=body(liveBands[1],right);
        v3.process(left,right,.60f);
        left=left*(1.f-liveStyle)+l4*liveStyle;
        right=right*(1.f-liveStyle)+r4*liveStyle;
    }else{
        const float detector=.5f*(left+right);
        v3.process(left,right,p.v3Color);
        finish.process(detector,left,right,p.v3Color,p.liveV4);
        liveStyle+=((p.liveV4?1.f:0.f)-liveStyle)*controlRate;
        if(!p.liveV4&&liveStyle<1.e-5f)liveStyle=0;
    }
    if(roomL)*roomL=left;if(roomR)*roomR=right;
    const float signal[2]={left,right};duckAmount+=(p.reverbDuck-duckAmount)*controlRate;
    const float power=static_cast<float>(std::min(16.0,(static_cast<double>(left)*left+static_cast<double>(right)*right)*.5));roomPower+=(power-roomPower)*(power>roomPower?roomAttack:roomRelease*(p.liveLevel?2.55f:1.f));const float activity=std::clamp((10*std::log10(std::max(1e-12f,roomPower))+36)/20,0.0f,1.0f);const float wetGain=1-(p.liveLevel?.635f:.75f)*duckAmount*activity;
    constexpr double combTimes[]{.0199,.0239,.0297,.0313,.0371,.0411,.0437,.0531};
    constexpr double allpassTimes[]{.005,.0033,.0017};
    float wet[2]={0,0},shortWet[2]={0,0},echoWet[2]={0,0},drySignal[2]={0,0},bloom[2]={0,0};
    for(int i=0;i<2;++i) {
        auto& c=channels[static_cast<std::size_t>(i)];float dry=signal[i];drySignal[i]=dry;
        const float echo=c.echo.tap(delaySamples);c.echo.push(dry+echo*p.delayFeedback);echoWet[i]=c.echoHigh.tick(c.echoLow.tick(echo));
        const float excitation=preDelaySamples>0?c.preDelay.tap(preDelaySamples):dry;
        const auto earlyTap=[&](double seconds){return c.preDelay.tap(preDelaySamples+static_cast<std::size_t>(rate*seconds));};
        const float early=.28f*earlyTap(.011+i*.002)+.19f*earlyTap(.019+i*.003)-.11f*earlyTap(.027-i*.002);
        const auto shortTap=[&](double sec){return c.preDelay.tap(static_cast<std::size_t>(rate*sec));};
        float small=.26f*shortTap(.007+i*.002)+.17f*shortTap(.011+i*.003);
        // A separate short room; it does not use the long room's decay or pre-delay.
        for(std::size_t j=0;j<c.shortComb.size();++j){
            const float v=c.shortComb[j].tap(c.shortSamples[j]);
            c.shortComb[j].push(dry+v*c.shortFeedback[j]);
            small+=v*.23f;
        }
        shortWet[i]=c.shortHigh.tick(c.shortLow.tick(small));
        if(!openRoom && p.v3Color>0.f){
            // The reference's offset early stereo returns. Do not add any
            // hidden reverb when the user sets the long-room slider to zero.
            // Work V3's diffuse early returns are offset between ears. Reuse
            // the prepared delay line, with no delay on the direct vocal.
            const auto at=[&](double seconds){return c.preDelay.tap(static_cast<std::size_t>(rate*seconds));};
            const float reflections=
                .074f*at(i==0?.040:.054)+.051f*at(i==0?.076:.067)+
                .038f*at(i==0?.113:.129)+.052f*at(i==0?.086:.109);
            bloom[i]=c.v3BloomHigh.tick(c.v3BloomLow.tick(reflections));
        }
        c.preDelay.push(dry);
        float room=0;
        for(std::size_t j=0;j<c.comb.size();++j) {const auto n=static_cast<std::size_t>(rate*(combTimes[j]+i*.0013));const float v=c.comb[j].tap(n);c.damping[j]=(1-p.damping)*v+p.damping*c.damping[j];c.comb[j].push(excitation+c.damping[j]*roomFeedbackNow[j]);room+=v*.175f;}
        for(std::size_t j=0;j<c.allpass.size();++j) {const auto n=static_cast<std::size_t>(rate*(allpassTimes[j]+i*.00013));room=c.allpass[j].diffuse(room,n);}
        wet[i]=c.roomHigh.tick(c.roomLow.tick(room+early));
    }
    const float middle=(wet[0]+wet[1])*.5f,side=(wet[0]-wet[1])*.5f*p.width;
    // Parallel returns are calibrated against the unchanged direct voice.
    const auto stage=roomMix(activity,glueNow,spreadNow,distanceNow);
    // Slightly stronger centre in the release so the ending survives mono
    // playback. All tails still follow the user's long-room and duck controls.
    const float releaseLift=p.liveLevel?
        (.99f-.09f*liveStyle)*(1.f+.43f*duckAmount*(1.f-activity)):
        1.f+liveStyle*duckAmount*(1.f-activity)*.55f;
    const float longMix=openRoom?0:2.0f*reverbNow*wetGain*stage.longGain*releaseLift;
    const float echoMix=(p.liveLevel?2.55f:1.35f)*delayNow*wetGain*stage.echoGain;
    const float shortMix=openRoom?0:1.6f*shortNow*(1-.32f*duckAmount*activity)*stage.shortGain;
    float wetL=(middle+side)*longMix+shortWet[0]*shortMix;
    float wetR=(middle-side)*longMix+shortWet[1]*shortMix;
    if(!openRoom){
        wetL+=(wetMud[0].tick(wetL)-wetL)*stage.wetTone;
        wetR+=(wetMud[1].tick(wetR)-wetR)*stage.wetTone;
        widenWet(wetL,wetR,stage.side);
    }
    const float stereoBloom=(p.liveLevel?.72f:1.f)*(.88f+.48f*(1.f-activity))*p.v3Color
        *std::clamp(reverbNow/.18f,0.f,1.45f);
    wetL+=echoWet[0]*echoMix+bloom[0]*stereoBloom;
    wetR+=echoWet[1]*echoMix+bloom[1]*stereoBloom;
    // Correct the wet stereo component only; the direct vocal and the mono
    // return are untouched. Widen a little more as the phrase releases.
    if(!openRoom && p.v3Color>0.f){
        const float center=.5f*(wetL+wetR)*(p.liveLevel?1.16f:1.f+.40f*liveStyle);
        const float width=1.f+p.v3Color*((p.liveLevel?.48f:1.55f)+.28f*(1.f-activity));
        const float across=.5f*(wetL-wetR)*width;
        wetL=center+across;wetR=center-across;
    }
    wetPeak=std::max(std::abs(wetL),std::abs(wetR));
    left=drySignal[0]*stage.direct+wetL;right=drySignal[1]*stage.direct+wetR;
    // A little band-limited room blooms at phrase endings. Don't change the
    // dry gain, the existing reverb/echo amount, or Antares' input.
    if(colorNow>0&&!openRoom){
        const float lift=.085f*colorNow*(1-.84f*activity)*(1-reverbNow/.4f);
        auto roomTail=[](Channel& c,float x) noexcept {return c.colorTailHigh.tick(c.colorTailLow.tick(x));};
        left+=roomTail(channels[0],middle+side)*lift;
        right+=roomTail(channels[1],middle-side)*lift;
    }
}
void Limiter::prepare(double sr) {lookahead=std::max<std::size_t>(1,static_cast<std::size_t>(sr*.001));for(auto& d:delay)d.prepare(sr,.003);recovery=static_cast<float>(std::exp(-1/(sr*.080)));reset();}
void Limiter::reset() noexcept {gain=1;hold=0;for(auto& d:delay)d.reset();}
void Limiter::process(float& l,float& r) noexcept {
    if(!std::isfinite(l)) l=0;
    if(!std::isfinite(r)) r=0;
    constexpr float ceiling=.891250938f;
    const float peak=std::max(std::abs(l),std::abs(r));const float target=peak>ceiling?ceiling/peak:1;
    if(target<gain){gain=target;hold=lookahead+1;}else if(hold>0)--hold;else gain=1-(1-gain)*recovery;
    const float a=delay[0].tap(lookahead),b=delay[1].tap(lookahead);delay[0].push(l);delay[1].push(r);
    l=std::clamp(a*gain,-ceiling,ceiling);r=std::clamp(b*gain,-ceiling,ceiling);
}
}

namespace vocal {
std::vector<float> resampleBandlimited(const float* input,std::size_t length,double fromRate,double toRate){
    if(fromRate<=0||toRate<=0||!input||length==0)return {};
    if(std::abs(fromRate-toRate)<.01)return {input,input+length};
    constexpr int taps=64,phases=2048;
    const double ratio=fromRate/toRate,cutoff=std::min(1.0,1/ratio)*.94;
    std::vector<float> table(phases*taps);
    for(int phase=0;phase<phases;++phase){double sum=0;const double fraction=static_cast<double>(phase)/phases;
        for(int tap=0;tap<taps;++tap){const double distance=tap-taps/2+1-fraction;const double z=pi*distance*cutoff;const double sinc=std::abs(z)<1e-12?1:std::sin(z)/z;const double w=.42-.5*std::cos(2*pi*tap/(taps-1))+.08*std::cos(4*pi*tap/(taps-1));const float c=static_cast<float>(cutoff*sinc*w);table[phase*taps+tap]=c;sum+=c;}
        for(int tap=0;tap<taps;++tap)table[phase*taps+tap]/=static_cast<float>(sum);
    }
    std::vector<float> result(static_cast<std::size_t>(std::llround(length/ratio)));
    for(std::size_t i=0;i<result.size();++i){const double position=i*ratio;auto centre=static_cast<long long>(std::floor(position));int phase=static_cast<int>(std::llround((position-centre)*phases));if(phase==phases){phase=0;++centre;}double value=0;const auto* coefficients=table.data()+phase*taps;
        for(int tap=0;tap<taps;++tap){const auto index=centre+tap-taps/2+1;if(index>=0&&index<static_cast<long long>(length))value+=input[index]*coefficients[tap];}result[i]=static_cast<float>(value);
    }return result;
}
}
