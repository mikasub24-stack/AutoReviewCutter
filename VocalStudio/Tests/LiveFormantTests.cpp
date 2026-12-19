#include "LiveFormant.h"
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <vector>
int main(){try{
 for(double sr:{44100.,48000.,96000.}){
    constexpr double pi=3.141592653589793;
    constexpr int block=128;
    vocal::LiveFormant f;f.prepare(sr,block);
    if(f.latency()<sr*.020||f.latency()>sr*.029)throw std::runtime_error("formant delay out of bounds");
    const int n=(int(sr*2)/block)*block;
    std::vector<float> l(n),r(n);
    for(int i=0;i<n;++i){
        float x=0;
        for(int h=1;h<10;++h){
            const double magnitude=.067*std::exp(-std::pow((h*200.-580.)/340.,2.))+.008;
            x+=static_cast<float>(magnitude*std::sin(2*pi*h*200.*i/sr));
        }
        l[i]=r[i]=x;
    }
    for(int i=0;i<n;i+=block)f.process(l.data()+i,r.data()+i,block);
    auto bin=[&](double hz){
        double a=0,b=0;
        for(int i=int(sr*.8);i<n;++i){if(!std::isfinite(l[i])||l[i]!=r[i])throw std::runtime_error("formant finite and linked");a+=l[i]*std::sin(2*pi*hz*i/sr);b+=l[i]*std::cos(2*pi*hz*i/sr);}
        return std::hypot(a,b);
    };
    const auto f0=bin(200.0);
    if(f0<1.0||f0<5.0*std::max(bin(191.0),bin(210.0)))throw std::runtime_error("original note moved");
    if(bin(600.0)<1.0)throw std::runtime_error("formant output missing harmonics");
 }
 std::cout<<"PASS: live formant note retained, bounded delay, finite linked output at three sample rates\n";
}catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}}
