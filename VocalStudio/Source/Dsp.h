#pragma once
#include <array>
#include <cstddef>
#include <vector>

namespace vocal {
struct MonitorRoute {bool wet,transition;int pluginDelay;};
constexpr MonitorRoute monitorRoute(bool live, bool quick, bool active, bool hold, int latency) noexcept {
    if(live&&quick)return {false,false,0};
    const bool transition=live&&(active||hold);
    return {active,transition,transition||active?latency:0};
}
constexpr double pi = 3.14159265358979323846;
float dbToGain(float db) noexcept;
float gainToDb(float gain) noexcept;
struct VocalParameters {
    bool bypass = false;
    float inputDb = 0, highPassHz = 80, warmthDb = -2, presenceDb = 2;
    float thresholdDb = -18, ratio = 3, makeupDb = 2, deEss = .35f;
    float shortReverb = 0, reverb = .10f, delay = .04f, delayMs = 240;
    float leveling=0,dynamicTame=0,reverbDuck=0,studioColor=0;
    float decaySeconds=1.2f,preDelayMs=20,damping=.65f,width=1,delayFeedback=.27f,deharsh=0;
};
VocalParameters preset(int index) noexcept;
std::vector<float> resampleBandlimited(const float*,std::size_t,double fromRate,double toRate);

class Biquad {
public:
    enum Type { highPass, lowPass, lowShelf, peak, bandPass };
    void configure(Type, double rate, double hz, double q, double db = 0) noexcept;
    float tick(float sample) noexcept;
    void reset() noexcept { z1 = z2 = 0; }
private:
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0;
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
    void processAmbience(float& left,float& right) noexcept;
    float gainReductionDb() const noexcept { return reduction; }
    float effectsPeak() const noexcept { return wetPeak; }
private:
    struct Channel {
        Biquad high, warmth, presence, ess, tame, harsh, colorBody, colorEdge, colorBandIn, colorBandOut, colorTailLow, colorTailHigh;
        Biquad roomLow, roomHigh, echoLow, echoHigh, shortLow, shortHigh;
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
