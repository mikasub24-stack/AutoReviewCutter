#include "OpenStudioRoom.h"
#include <signalsmith-basics/reverb.h>
#include <algorithm>
#include <cmath>
namespace vocal {
struct OpenStudioRoom::Impl {
    signalsmith::basics::ReverbFloat shortRoom,longRoom;
    bool ready=false;
};
OpenStudioRoom::OpenStudioRoom():impl(std::make_unique<Impl>()){}
OpenStudioRoom::~OpenStudioRoom()=default;
bool OpenStudioRoom::prepare(double rate,int block){
    auto& [small,longer,ready]=*impl;
    ready=small.configure(rate,block,2)&&longer.configure(rate,block,2)
        &&small.latencySamples()==0&&longer.latencySamples()==0;
    if(!ready)return false;
    for(auto* v:{&small,&longer}){
        v->dry=0;v->wet=1;v->lowCutHz=160;v->highCutHz=7000;v->detune=2;
    }
    small.roomMs=22;small.rt20=.45/3.;small.early=1.55;
    longer.roomMs=66;longer.rt20=1.9/3.;longer.early=.65;longer.highDampRate=2.5;
    return true;
}
bool OpenStudioRoom::isReady() const noexcept{return impl->ready;}
void OpenStudioRoom::reset(){if(impl->ready){impl->shortRoom.reset();impl->longRoom.reset();}}
void OpenStudioRoom::process(const float* const* input,float* const* shortReturn,float* const* longReturn,int size,double longSeconds){
    if(!impl->ready||size<=0)return;
    impl->longRoom.rt20=std::isfinite(longSeconds)?std::clamp(longSeconds,.3,4.)/3.:.6;
    impl->shortRoom.process(input,shortReturn,size);impl->longRoom.process(input,longReturn,size);
}
}
