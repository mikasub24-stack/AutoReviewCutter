#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <vector>
#include "signalsmith-stretch.h"
namespace vocal {
class LiveFormant {
    signalsmith::stretch::SignalsmithStretch<float> shifter{104};
    std::vector<float> input,output;
public:
    void prepare(double sr,int frames){
        // Short windows keep the realtime voice option distinct from the offline renderer.
        const int window=std::max(128,static_cast<int>(std::lround(sr*.020)));
        const int hop=std::max(32,static_cast<int>(std::lround(sr*.005)));
        shifter.configure(1,window,hop,true);
        shifter.setTransposeFactor(1.f);shifter.setFormantSemitones(4.3f);shifter.setFormantBase(0);
        input.assign(std::max(1,frames),0.f);output.assign(input.size(),0.f);
    }
    void reset(){shifter.reset();}
    int latency() const{return shifter.inputLatency()+shifter.outputLatency();}
    void process(float* l,float* r,int n){
        if(n<=0||static_cast<std::size_t>(n)>input.size())return;
        for(int i=0;i<n;++i){const float x=.5f*(l[i]+r[i]);input[i]=std::isfinite(x)?x:0.f;}
        std::array<float*,1> in{input.data()},out{output.data()};
        shifter.process(in,n,out,n);
        for(int i=0;i<n;++i){const float y=output[i];l[i]=r[i]=std::isfinite(y)?std::clamp(y,-2.f,2.f):0.f;}
    }
};
}
