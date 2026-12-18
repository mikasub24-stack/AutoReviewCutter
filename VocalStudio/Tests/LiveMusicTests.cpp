#include "LiveMusic.h"
#include "Pitch.h"
#include "Dsp.h"
#include <array>
#include <chrono>
#include <thread>
#include <cmath>
#include <iostream>
#include <stdexcept>
namespace {void check(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}}
int main(){try{
    {
        vocal::LiveToneLock tracker;
        vocal::LiveKey detected{0,false,.9,1,1};
        tracker.observe(detected,false,true);
        // Real 48kHz triad progressions, transposed twice during one video.
        std::vector<float> passage;
        for(int shift:{1,2}){
            passage.clear();
            const int progression[][3]={{60,64,67},{65,69,72},{67,71,74},{60,64,67}};
            for(int i=0;i<4*48000;++i){
                float v=0;
                for(int note:progression[i/48000])
                    v+=static_cast<float>(.1*std::sin(2*vocal::pi*440*std::pow(2.,(note+shift-69)/12.)*i/48000));
                passage.push_back(v);
            }
            detected.section=vocal::analyseSection(passage);
            check(detected.section.tonic==shift,"live harmony pitch classes");
            ++detected.revision;
            for(int j=0;j<40;++j)tracker.observe(detected,false,true);
            check(tracker.get().tonic==shift-1&&!tracker.waiting(),"polling is not additional key evidence");
            ++detected.revision;tracker.observe(detected,true,true);
            check(tracker.get().tonic==shift-1,"ads do not change key");
            for(int j=0;j<4;++j){++detected.revision;tracker.observe(detected,false,true);}
            check(tracker.get().tonic==shift&&!tracker.waiting(),"auto-follow confirmed modulation");
        }
        detected.section.tonic=3;detected.section.notes.fill(0);
        for(int n:{3,7,10})detected.section.notes[n]=1./3;
        for(int j=0;j<6;++j){++detected.revision;tracker.observe(detected,false,true);}
        check(tracker.get().tonic==2,"a borrowed chord cannot change the held key");
        detected.section={3,false,.91};
        for(int n:{3,5,7,8,10,0,2})detected.section.notes[n]=detected.section.recent[n]=1./7;
        for(int j=0;j<4;++j){
            ++detected.revision;
            detected.section.tonic=j%2?0:3;
            detected.section.minor=(j%2)!=0;
            tracker.observe(detected,false,true);
        }
        check(tracker.get().tonic==3&&!tracker.get().minor,"relative candidates agree on the new note set");
        tracker.clear(2);tracker.observe(detected,false,true);
        check(tracker.get().tonic==-1,"reject stale analysis");
    }
    vocal::LiveMusic live;live.gain=1;live.start();std::atomic<bool> cancel{false};std::atomic<float> progress{0};
    constexpr int block=480,rate=48000;std::array<float,block> source{},left{},right{};std::uint64_t frame=0;
    for(int semitones:{0,-1,1,-12,12}){
        live.setSemitones(semitones);vocal::AudioChannels captured(1);double difference=0,energy=0;const auto start=std::chrono::steady_clock::now();
        for(int packet=0;packet<170;++packet){for(int i=0;i<block;++i,++frame)source[i]=static_cast<float>(.2*std::sin(2*vocal::pi*220*frame/rate));const float* inputs[]={source.data(),source.data()};check(live.push(inputs,2,block)==block,"live input FIFO overflow");live.render(left.data(),right.data(),block,rate);if(packet>70)for(int i=0;i<block;++i){check(std::isfinite(left[i])&&std::isfinite(right[i]),"finite live audio");difference+=std::pow(left[i]-right[i],2);energy+=left[i]*left[i];captured[0].push_back(left[i]);}std::this_thread::sleep_until(start+std::chrono::milliseconds(10*(packet+1)));}
        std::cout<<"stereo difference ratio="<<difference/std::max(1e-20,energy)<<"\n";check(difference/std::max(1e-20,energy)<.0001,"live stereo coherence");auto found=vocal::analysePitch(captured,rate,true,cancel,progress);const double expected=220*std::pow(2,semitones/12.0),cents=1200*std::log2(found.medianHz/expected);std::cout<<semitones<<" semitones: "<<found.medianHz<<" Hz, "<<cents<<" cents\n";check(std::isfinite(cents)&&std::abs(cents)<15,"live transpose pitch accuracy");
    }
    const auto before=live.key();live.beginSong();const auto after=live.key();check(after.tonic==-1&&after.generation>before.generation,"new song must clear prior key");check(live.semitones()==12,"song change must preserve user's transpose");
    live.setSemitones(3);const double chords[4][3]={{261.625565,329.627557,391.995436},{349.228231,440,523.251131},{391.995436,493.883301,587.329536},{261.625565,329.627557,391.995436}};const auto keyStart=std::chrono::steady_clock::now();
    for(int packet=0;packet<850;++packet){for(int i=0;i<block;++i){source[i]=0;for(double hz:chords[(packet/100)%4])source[i]+=static_cast<float>(.08*std::sin(2*vocal::pi*hz*(packet*block+i)/rate));}const float* inputs[]={source.data(),source.data()};live.push(inputs,2,block);live.render(left.data(),right.data(),block,rate);std::this_thread::sleep_until(keyStart+std::chrono::milliseconds(10*(packet+1)));}
    const auto key=live.key();std::cout<<"live raw key="<<key.tonic<<" minor="<<key.minor<<" confidence="<<key.confidence<<"\n";check(key.tonic==0&&!key.minor,"key detector must hear original C major, independent of +3 music transpose");
    live.setSemitones(0);live.render(left.data(),right.data(),block,44100);for(float s:left)check(std::isfinite(s),"44.1k resampling finite");live.stop();auto stats=live.statistics();check(stats.inputFrames==(5*170+850)*block,"source duration/frame count");check(stats.outputFrames==(5*170+850)*block+block,"render duration/frame count");check(stats.droppedFrames==0,"no dropped real-time frames");std::cout<<"PASS: live +/- one semitone and octave, stereo, duration, rate conversion and song reset\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}}
