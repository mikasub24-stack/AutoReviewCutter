#include "OpenStudioRoom.h"
#include <array>
#include <cmath>
#include <stdexcept>
#include <iostream>
int main(){
 for(double rate:{44100.,48000.,96000.}){
    constexpr int size=128;
    vocal::OpenStudioRoom room;
    if(!room.prepare(rate,size))throw std::runtime_error("prepared stereo wet sends");
    std::array<float,size> l{},r{},a{},b{},c{},d{};
    const float* input[]={l.data(),r.data()};
    float* s[]={a.data(),b.data()},*p[]={c.data(),d.data()};
    double early=0,late=0,lateShort=0;
    for(int pos=0;pos<int(rate*3);pos+=size){
        for(int i=0;i<size;++i){
            const double t=(pos+i)/rate-1.;
            l[i]=r[i]=t>=0&&t<.4 ? .17f*std::sin(2*3.141592653589793*207*t):0;
        }
        room.process(input,s,p,size,1.9);
        for(int i=0;i<size;++i){
            const double t=(pos+i)/rate-1.;
            if(!std::isfinite(a[i])||!std::isfinite(c[i]))throw std::runtime_error("finite stereo return");
            if(t>.4&&t<.54)early+=a[i]*a[i];
            if(t>.8&&t<1.25){late+=c[i]*c[i];lateShort+=a[i]*a[i];}
        }
    }
    if(!(early>1e-4&&late>1e-4&&late>50*lateShort))throw std::runtime_error("room rings short; second return still audible after silence");
    room.reset();l.fill(0);r.fill(0);
    for(int bidx=0;bidx<12;++bidx){room.process(input,s,p,size,1.9);
       for(int i=0;i<size;++i)if(std::abs(a[i])>1e-8||std::abs(c[i])>1e-8)throw std::runtime_error("old session tail survives reset");}
    std::cout<<rate<<": short early energy="<<early<<", long late energy="<<late<<", short late energy="<<lateShort<<'\n';
 }
}
