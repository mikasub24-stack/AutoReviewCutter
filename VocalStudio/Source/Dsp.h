#pragma once
#include <array>
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <vector>

namespace vocal {
struct MonitorRoute {bool wet,transition;int pluginDelay;};
constexpr MonitorRoute monitorRoute(bool live, bool quick, bool active, bool hold, int latency) noexcept {
    if(live&&quick)return {false,false,0};
    const bool transition=live&&(active||hold);
    return {active,transition,transition||active?latency:0};
}
// Add gain to the direct vocal, without riding the independent FX returns.
constexpr float rideDryVocal(float mixed, float dry, float gain) noexcept {
    return mixed + dry * (gain - 1.f);
}
constexpr double pi = 3.14159265358979323846;
float dbToGain(float db) noexcept;
float gainToDb(float gain) noexcept;
struct VocalParameters {
    bool bypass = false;
    bool preparedEq = false;
    bool liveV4 = false,liveLevel=false;
    float v3Color=0,ride=0;
    float bodyLift=0,nasalCut=0,edgeCut=0,lofi=0,air=0,unmud=0,glue=0,spread=0,distance=0;
    float inputDb = 0, highPassHz = 80, warmthDb = -2, presenceDb = 2;
    float thresholdDb = -18, ratio = 3, makeupDb = 2, deEss = .35f;
    float shortReverb = 0, reverb = .10f, delay = .04f, delayMs = 240;
    float leveling=0,dynamicTame=0,reverbDuck=0,studioColor=0;
    float decaySeconds=1.2f,preDelayMs=20,damping=.65f,width=1,delayFeedback=.27f,deharsh=0;
};
VocalParameters preset(int index) noexcept;
VocalParameters livePreset(bool useV4) noexcept;
std::vector<float> resampleBandlimited(const float*,std::size_t,double fromRate,double toRate);

class Biquad {
public:
    enum Type { highPass, lowPass, lowShelf, highShelf, peak, bandPass };
    void configure(Type, double rate, double hz, double q, double db = 0) noexcept;
    float tick(float sample) noexcept;
    void reset() noexcept { z1 = z2 = 0; }
private:
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
};
struct WetRoomMix {
    float shortGain=1,longGain=1,echoGain=1,direct=1,side=1,wetTone=0;
};
WetRoomMix roomMix(float activity,float glue,float spread,float distance) noexcept;
inline void widenWet(float& l,float& r,float sideGain) noexcept{
    if(sideGain==1.f)return;
    const float side=(l-r)*.5f*(sideGain-1.f);
    l+=side;r-=side;
}
class VocalMixStrip {
public:
    void prepare(double sampleRate) noexcept {
        const auto rate=std::clamp(sampleRate,8000.,192000.);
        const double centres[]{185,930,3100};
        const double q[]{.78,1.3,1.15};
        for(auto& channel:bands)for(int i=0;i<3;++i) {
            channel[i].configure(Biquad::bandPass,rate,centres[i],q[i]);
            channel[i].reset();
        }
        attack=static_cast<float>(1-std::exp(-1/(rate*.012)));
        release=static_cast<float>(1-std::exp(-1/(rate*.120)));
        reset();
    }
    void reset() noexcept{for(auto& side:bands)for(auto& b:side)b.reset();energy.fill(0);gain.fill(0);wide=0;}
    // Three independent controls, processing only the direct vocal, not the beat.
    // This shapes frequency bands; it does not shift a note or synthesize a new one.
    void process(float& left,float& right,float low,float nasal,float sharp) noexcept {
        const float a[2]={left,right};
        float current[2][3];
        const float power=(left*left+right*right)*.5f;
        update(wide,power);
        for(int j=0;j<3;++j){
            for(int i=0;i<2;++i)current[i][j]=bands[i][j].tick(a[i]);
            const float band=(current[0][j]*current[0][j]+current[1][j]*current[1][j])*.5f;
            update(energy[j],band);
            const float weight=energy[j]/std::max(wide,1e-8f);
            const float gate=std::clamp((wide-0.00006f)/0.00024f,0.f,1.f);
            const float amount=std::clamp(j==0?low:j==1?nasal:sharp,0.f,1.f);
            const float target=j==0?
                .48f*amount*gate*std::clamp((weight-.12f)*2.4f,0.f,1.f):
                -.54f*amount*gate*std::clamp((weight-.17f)*2.1f,0.f,1.f);
            const float alpha=std::abs(target)>std::abs(gain[j])?attack:release;
            gain[j]+=(target-gain[j])*alpha;
        }
        for(int j=0;j<3;++j){left+=current[0][j]*gain[j];right+=current[1][j]*gain[j];}
    }
private:
    void update(float& z,float v) const noexcept {z+=(v-z)*(v>z?attack:release);}
    std::array<std::array<Biquad,3>,2> bands;
    std::array<float,3> energy{},gain{};
    float wide=0,attack=0,release=0;
};

// Post-tuner vowel tone. Never transpose the voice or trigger another tuner.
class V3Tone {
public:
    void prepare(double rate) noexcept;
    void reset() noexcept;
    void process(float& l,float& r,float target) noexcept;
private:
    struct Bands { Biquad low,heart,body,diction,bite,hiss,drive,returnBand; };
    std::array<Bands,2> bands;
    float amount=0,voice=0,ess=0,edge=0,rise=0,fall=0,slew=0;
};
// Causal level and tone correction for V3. Analysis uses only past samples.
// The direct path is never buffered and both ears use the same control signal.
class V3Finish {
public:
    void prepare(double rate) noexcept;
    void reset() noexcept;
    void process(float detector,float& left,float& right,float mix,bool useV4=false) noexcept;
private:
    struct FilterBank { Biquad focus,shine,exciter,top,body,upper,lower,airCut,airCut2,cloud,definition,soften; };
    std::array<FilterBank,2> filters;
    Biquad low,bright;
    float lowPower=0,highPower=0,inputPower=0,envelope=0,reference=0;
    float style=0,breath=0,smoothDb=0,clarity=0,amount=0;
    float fast=0,slow=0,track=0,history=0,rise=0,fall=0,opening=0,closing=0,relax=0;
    double phase=0,increment=0;
    int hold=0,breathStart=0,breathFull=0;
};

// The aligned backing is a detector only. The rider never writes to the music bus.
class VoiceRide {
public:
    void prepare(double rate) noexcept;
    void reset() noexcept {voice=music=activity=boost=0;}
    float next(float dryL,float dryR,float backingL,float backingR,float mix,bool useV4=false) noexcept;
private:
    float voice=0,music=0,activity=0,boost=0;
    float attack=0,release=0,average=0,up=0,down=0;
};
// Dry-only make-up for a softly sung live vocal. The activity gate prevents
// chasing breath/noise; the peak cap keeps a loud vowel out of the limiter.
class V3DirectLevel {
public:
    void prepare(double rate) noexcept;
    void reset() noexcept {level=peak=boost=0;}
    float next(float l,float r,float amount) noexcept;
private:
    float level=0,peak=0,boost=0,blend=0,rise=0,fall=0,up=0,down=0;
};
class Delay {
public:
    void prepare(double rate, double maximumSeconds);
    void reset() noexcept;
    float tap(std::size_t samples) const noexcept;
    void push(float sample) noexcept;
    float diffuse(float sample,std::size_t samples) noexcept;
    std::size_t capacity() const noexcept { return data.size(); }
private:
    std::vector<float> data;
    std::size_t cursor = 0;
};
// Per-sample live transition. The untreated path is delayed by the VST's
// declared latency, so switching tune on/off does not shift the beat.
class NoiseExpander {
public:
    void prepare(double rate) noexcept;
    void reset() noexcept {peak=amount=0;gain=1;}
    void process(float& l,float& r,float strength) noexcept;
private:
    float peak=0,amount=0,gain=1,detectorRise=1,detectorFall=1,open=1,close=1;
};
class LiveTuneBlend {
public:
    void prepare(double rate);
    void reset() noexcept;
    bool beginBlock(bool wet,std::size_t latency) noexcept;
    void capture(float dryL,float dryR,float& alignedL,float& alignedR) noexcept;
    void mix(float alignedL,float alignedR,float& left,float& right) noexcept;
private:
    std::array<Delay,2> dry;
    std::size_t latency=0,warm=0,readySamples=0;
    float gain=0,step=1;
    bool running=false,requested=false;
};
class VocalChain {
public:
    void prepare(double sampleRate);
    void reset() noexcept;
    void setParameters(const VocalParameters&) noexcept;
    void process(float& left, float& right) noexcept;
    void processDry(float& left,float& right) noexcept;
    void processAmbience(float& left,float& right,bool openRoom=false,float* roomL=nullptr,float* roomR=nullptr) noexcept;
    float gainReductionDb() const noexcept { return reduction; }
    float effectsPeak() const noexcept { return wetPeak; }
private:
    struct Channel {
        Biquad high, warmth, presence, ess, tame, harsh, colorBody, colorEdge, colorBandIn, colorBandOut, colorTailLow, colorTailHigh;
        Biquad roomLow, roomHigh, echoLow, echoHigh, shortLow, shortHigh, v3BloomLow, v3BloomHigh;
        std::array<Delay,3> shortComb;
        std::array<std::size_t,3> shortSamples{};
        std::array<float,3> shortFeedback{};
        Delay echo,preDelay;
        std::array<Delay, 8> comb;
        std::array<float, 8> damping {};
        std::array<Delay, 3> allpass;
    };
    std::array<Channel, 2> channels;
    VocalParameters p;
    VocalMixStrip mixStrip;
    struct LiveBand {Biquad chest,note,air,focus;};
    std::array<LiveBand,2> liveBands;
    V3Tone v3;
    V3Finish finish;
    std::array<Biquad,2> lofiHigh,lofiLow,airShelf,essSense,lowMud,wetMud;
    float airNow=0,unmudNow=0,glueNow=0,spreadNow=0,distanceNow=0,essSensePower=0,airWidePower=0;
    float airDetectAttack=.01f,airDetectRelease=.001f;
    float lofiNow=0,liveStyle=0;
    double rate = 48000;
    float envelope = 0, essEnvelope = 0, compression = 1, reduction = 0;
    float levelPower=0,levelDb=0,harshPower=0,harshGain=0,roomPower=0;
    float levelAmount=0,tameAmount=0,duckAmount=0,controlRate=.001f;
    float powerRate=.001f,levelUp=.001f,levelDown=.001f,tameAttack=.001f,tameRelease=.001f,roomAttack=.001f,roomRelease=.001f;
    float preGain = 1, makeup = 1, attack = .99f, release = .999f, essRelease = .999f;
    float gainNow=1,makeupNow=1,reverbNow=0,shortNow=0,delayNow=0,colorNow=0;
    bool dryPrimed=false,ambiencePrimed=false;
    std::size_t delaySamples = 1,preDelaySamples=1;
    float wetPeak=0;
    std::array<float,8> roomFeedback{},roomFeedbackNow{};
};
class Limiter {
public:
    void prepare(double sampleRate);
    void reset() noexcept;
    void process(float& left, float& right) noexcept;
    std::size_t latency() const noexcept { return lookahead; }
    float gainReductionDb() const noexcept { return -gainToDb(gain); }
private:
    std::array<Delay, 2> delay;
    std::size_t lookahead = 48, hold = 0;
    float gain = 1, recovery = .999f;
};
}
