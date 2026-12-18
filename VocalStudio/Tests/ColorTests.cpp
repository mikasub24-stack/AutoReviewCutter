#include "Dsp.h"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <stdexcept>
void check(bool ok,const char* desc){if(!ok)throw std::runtime_error(desc);}
double measure(double sr,double hz,float color){
 vocal::VocalChain v;v.prepare(sr);vocal::VocalParameters p;p.reverb=p.delay=0;p.studioColor=color;v.setParameters(p);double sum=0;
 for(int i=0;i<static_cast<int>(sr);++i){float x=.1f*std::sin(2*vocal::pi*hz*i/sr),l=x,r=-x;v.processAmbience(l,r);
 check(std::isfinite(l)&&std::isfinite(r),"finite stereo output");
 if(color==0)check(l==x&&r==-x,"default off must be bit-transparent");
 if(i>sr/2)sum+=l*l;}
 return std::sqrt(2*sum/sr);
}
int main(){try {
 for(auto sr:{44100.,48000.,96000.}){
  auto db=[&](double hz){return 20*std::log10(measure(sr,hz,1)/measure(sr,hz,0));};
  const auto body=db(200),edge=db(3100);
  std::cout<<sr<<" Hz: body "<<body<<" dB, edge "<<edge<<" dB\n";
  check(body>1.8&&body<3.4,"audible but bounded warmth");
  check(edge<-3.5&&edge>-4.6,"defined reduction of harsh edge");
 }
 vocal::VocalChain v;v.prepare(48000);vocal::VocalParameters p;p.reverb=p.delay=0;v.setParameters(p);
 for(int i=0;i<5000;i++){float l=.125f,r=l;v.processAmbience(l,r);}
 p.studioColor=1;v.setParameters(p);float l=.125f,r=l;v.processAmbience(l,r);
 check(std::abs(l-.125f)<.0005f,"enabling color must not produce a sudden jump");
 for(int i=0;i<48000;++i){l=r=.125f;v.processAmbience(l,r);}
 p.studioColor=0;v.setParameters(p);
 for(int i=0;i<48000;++i){l=r=.125f;v.processAmbience(l,r);}
 check(l==.125f&&r==.125f,"A/B off returns exact clean signal");
 {
  vocal::VocalChain wet,off;wet.prepare(48000);off.prepare(48000);
  vocal::VocalParameters tail;tail.reverb=tail.delay=0;tail.studioColor=1;wet.setParameters(tail);
  tail.studioColor=0;off.setParameters(tail);
  double phraseEnd=0,late=0,dryTail=0;
  for(int i=0;i<144000;++i){
    const float x=i<48000?.28f*std::sin(2*vocal::pi*220*i/48000):0;
    float l=x,r=x,dl=x,dr=x;wet.processAmbience(l,r);off.processAmbience(dl,dr);
    if(i>50400&&i<60000){phraseEnd+=l*l+r*r;dryTail+=dl*dl+dr*dr;}
    if(i>120000)late+=l*l+r*r;
    check(std::isfinite(l)&&std::abs(l)<.6f,"tail preserves headroom");
  }
  check(dryTail==0&&phraseEnd>1e-6&&phraseEnd<2.0,"light room tail only with the studio color");
  check(late<phraseEnd*1e-5,"room tail decays without ringing indefinitely");
 }
 std::cout<<"PASS: Studio color, bounded response, clean default, smooth A/B and phrase tail\n";
 return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
